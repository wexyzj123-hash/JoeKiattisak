"""envstore/ledger.py — บัญชีแยกประเภทสต็อก (เพิ่มอย่างเดียว): ยอดคงเหลือ = ผลรวม movements.qty"""
from __future__ import annotations

from contextlib import contextmanager

from .items import effective_min

MAX_QTY = 1_000_000


class InsufficientStock(Exception):
    def __init__(self, balance: int):
        super().__init__(f"คงเหลือ {balance:,} ไม่พอ")
        self.balance = balance


def parse_qty(raw, *, allow_zero: bool = False) -> int:
    text = (str(raw) if raw is not None else "").strip()
    low = 0 if allow_zero else 1
    if not text.isascii() or not text.isdigit() or len(text) > 8 or not (low <= int(text) <= MAX_QTY):
        raise ValueError(f"จำนวนต้องเป็นจำนวนเต็มตั้งแต่ {low:,} ถึง {MAX_QTY:,}")
    return int(text)


def ascii_int(raw, maxlen: int = 7):
    """จำนวนเต็มไม่ติดลบจากตัวเลข 0-9 แบบ ASCII เท่านั้น (ไม่รับเลขไทย/ยกกำลัง/ยาวเกิน) — ไม่ถูกต้องคืน None"""
    text = (str(raw) if raw is not None else "").strip()
    return int(text) if text.isascii() and text.isdigit() and len(text) <= maxlen else None


@contextmanager
def txn(db):
    """ล็อกเขียนทันที (BEGIN IMMEDIATE) ถ้ายังไม่อยู่ใน transaction; ผิดพลาดแล้ว ROLLBACK ทั้งหมด"""
    if db.in_transaction:
        yield
        return
    db.execute("BEGIN IMMEDIATE")
    try:
        yield
    except BaseException:
        db.execute("ROLLBACK")
        raise
    else:
        db.execute("COMMIT")


def balance(db, item_id: int) -> int:
    return db.execute("SELECT COALESCE(SUM(qty), 0) FROM movements WHERE item_id=?", (item_id,)).fetchone()[0]


def balances(db) -> dict[int, int]:
    return {r[0]: r[1] for r in db.execute("SELECT item_id, SUM(qty) FROM movements GROUP BY item_id")}


def _write(db, item_id, kind, qty, *, user_id=None, ref_type="", ref_id=None, reason="", note="") -> int:
    cur = db.execute("INSERT INTO movements(item_id, kind, qty, ref_type, ref_id, reason, note, user_id) VALUES(?,?,?,?,?,?,?,?)",
                     (item_id, kind, qty, ref_type, ref_id, reason, note, user_id))
    return cur.lastrowid


def receive(db, item_id, qty, *, user_id=None, ref_type="", ref_id=None, note="") -> int:
    if not isinstance(qty, int) or not (1 <= qty <= MAX_QTY):
        raise ValueError(f"จำนวนต้องเป็นจำนวนเต็มตั้งแต่ 1 ถึง {MAX_QTY:,}")
    with txn(db):
        return _write(db, item_id, "receipt", qty, user_id=user_id, ref_type=ref_type, ref_id=ref_id, note=note)


def issue(db, item_id, qty, *, user_id=None, note="", to_whom="") -> int:
    if not isinstance(qty, int) or not (1 <= qty <= MAX_QTY):
        raise ValueError(f"จำนวนต้องเป็นจำนวนเต็มตั้งแต่ 1 ถึง {MAX_QTY:,}")
    with txn(db):
        have = balance(db, item_id)
        if qty > have:
            raise InsufficientStock(have)
        return _write(db, item_id, "issue", -qty, user_id=user_id, note=note, reason=to_whom)


def adjust(db, item_id, delta, *, reason, user_id=None, kind="adjust", ref_type="", ref_id=None) -> int:
    if not (reason or "").strip():
        raise ValueError("ต้องระบุเหตุผลการปรับยอด")
    if not isinstance(delta, int) or delta == 0 or abs(delta) > MAX_QTY:
        raise ValueError("จำนวนปรับยอดไม่ถูกต้อง")
    with txn(db):
        if balance(db, item_id) + delta < 0:
            raise ValueError("ปรับแล้วยอดคงเหลือจะติดลบ")
        return _write(db, item_id, kind, delta, user_id=user_id, reason=reason.strip(), ref_type=ref_type, ref_id=ref_id)


def history(db, item_id: int, limit: int = 200):
    return db.execute("SELECT m.*, u.name AS user_name FROM movements m LEFT JOIN users u ON u.id=m.user_id "
                      "WHERE m.item_id=? ORDER BY m.id DESC LIMIT ?", (item_id, limit)).fetchall()


def status(item, bal: int) -> str:
    mn = effective_min(item)
    if bal <= 0:
        return "หมด"
    if bal < mn:
        return "ต่ำกว่า Min"
    if bal == mn:
        return "ถึง Min"
    return "ปกติ"


def bar(item, bal: int) -> dict:
    mx = max(item["max_qty"], 1)
    return {"pct": max(0, min(100, round(bal * 100 / mx))), "min_pct": max(0, min(100, round(effective_min(item) * 100 / mx))),
            "low": status(item, bal) != "ปกติ"}
