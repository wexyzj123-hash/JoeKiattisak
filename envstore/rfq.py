"""envstore/rfq.py — รายการขอราคา (RFQ): ไม่มีราคา ไม่มีขั้นอนุมัติ; ร่าง → ส่งแล้ว → รับครบ/ปิด (หรือยกเลิก)"""
from __future__ import annotations

from datetime import date, datetime

from . import ledger, reorder
from .ledger import txn, parse_qty

STATUS_TH = {"draft": "ร่าง", "sent": "ส่งขอราคาแล้ว", "received": "รับครบแล้ว", "closed": "ปิด (รับไม่ครบ)", "cancelled": "ยกเลิก"}
MAX_TEXT = 300


def next_number(db, today=None) -> str:
    today = today or date.today()
    key = f"rfq-{today:%y%m}"
    db.execute("INSERT INTO doc_counters(key, n) VALUES(?, 0) ON CONFLICT(key) DO NOTHING", (key,))
    db.execute("UPDATE doc_counters SET n = n + 1 WHERE key=?", (key,))
    n = db.execute("SELECT n FROM doc_counters WHERE key=?", (key,)).fetchone()[0]
    return f"RFQ-{today:%y%m}-{n:04d}"


def create_from_suggestions(db, *, user_id, item_ids=None) -> int:
    with txn(db):
        sug = [s for s in reorder.suggestions(db) if item_ids is None or s["item_id"] in item_ids]
        if not sug:
            raise ValueError("ไม่มีรายการที่ต้องขอราคา")
        rid = db.execute("INSERT INTO rfqs(number, created_by) VALUES(?,?)", (next_number(db), user_id)).lastrowid
        for s in sug:
            db.execute("INSERT INTO rfq_lines(rfq_id, item_id, spec, qty, unit, reason) VALUES(?,?,?,?,?,?)",
                       (rid, s["item_id"], s["spec"], s["qty"], s["unit"], s["reason"]))
        return rid


def get(db, rfq_id):
    return db.execute("SELECT r.*, u.name AS creator FROM rfqs r LEFT JOIN users u ON u.id=r.created_by WHERE r.id=?", (rfq_id,)).fetchone()


def lines(db, rfq_id):
    return db.execute("SELECT l.*, i.name_th FROM rfq_lines l JOIN items i ON i.id=l.item_id WHERE l.rfq_id=? ORDER BY l.id", (rfq_id,)).fetchall()


def _require_status(db, rfq_id, *allowed):
    r = get(db, rfq_id)
    if r is None or r["status"] not in allowed:
        raise ValueError("ทำรายการนี้ไม่ได้ในสถานะปัจจุบันของใบขอราคา")
    return r


def update_lines(db, rfq_id, updates: list[dict]) -> list[str]:
    errors, clean = [], []
    for u in updates:
        brand, spec = (u.get("brand_wanted") or "").strip(), (u.get("spec") or "").strip()
        if len(brand) > MAX_TEXT or len(spec) > MAX_TEXT:
            errors.append(f"ข้อความยาวเกิน {MAX_TEXT} ตัวอักษร")
            continue
        try:
            clean.append((u["line_id"], brand, spec, parse_qty(u.get("qty"))))
        except ValueError as exc:
            errors.append(str(exc))
    if errors:
        return errors
    with txn(db):
        try:
            _require_status(db, rfq_id, "draft")
        except ValueError as exc:
            return [str(exc)]
        for line_id, brand, spec, qty in clean:
            db.execute("UPDATE rfq_lines SET brand_wanted=?, spec=?, qty=? WHERE id=? AND rfq_id=?", (brand, spec, qty, line_id, rfq_id))
    return []


def add_line(db, rfq_id, item_id, qty) -> None:
    with txn(db):
        _require_status(db, rfq_id, "draft")
        it = db.execute("SELECT * FROM items WHERE id=? AND active=1", (item_id,)).fetchone()
        if it is None:
            raise ValueError("ไม่พบรายการอุปกรณ์")
        if db.execute("SELECT 1 FROM rfq_lines WHERE rfq_id=? AND item_id=?", (rfq_id, item_id)).fetchone():
            raise ValueError("รายการนี้อยู่ในใบขอราคาแล้ว")
        db.execute("INSERT INTO rfq_lines(rfq_id, item_id, spec, qty, unit, reason) VALUES(?,?,?,?,?,'เพิ่มเอง')",
                   (rfq_id, item_id, it["spec"], parse_qty(qty), it["unit"]))


def remove_line(db, rfq_id, line_id) -> None:
    with txn(db):
        _require_status(db, rfq_id, "draft")
        db.execute("DELETE FROM rfq_lines WHERE id=? AND rfq_id=?", (line_id, rfq_id))


def mark_sent(db, rfq_id, supplier: str) -> None:
    supplier = (supplier or "").strip()
    if len(supplier) > 200:
        raise ValueError("ชื่อผู้ขายยาวเกิน 200 ตัวอักษร")
    with txn(db):
        _require_status(db, rfq_id, "draft")
        if not db.execute("SELECT 1 FROM rfq_lines WHERE rfq_id=?", (rfq_id,)).fetchone():
            raise ValueError("ใบขอราคาต้องมีอย่างน้อย 1 รายการ")
        db.execute("UPDATE rfqs SET status='sent', supplier=?, sent_at=datetime('now','localtime') WHERE id=?", (supplier, rfq_id))


def cancel(db, rfq_id) -> None:
    with txn(db):
        _require_status(db, rfq_id, "draft", "sent")
        if db.execute("SELECT 1 FROM rfq_lines WHERE rfq_id=? AND received_qty>0", (rfq_id,)).fetchone():
            raise ValueError("มีการรับของเข้าแล้ว ยกเลิกไม่ได้ — ใช้ «ปิดใบขอราคา»")
        db.execute("UPDATE rfqs SET status='cancelled', closed_at=datetime('now','localtime') WHERE id=?", (rfq_id,))


def receive_lines(db, rfq_id, received: dict, *, user_id) -> list[str]:
    """received: line_id → ข้อความจำนวนที่รับ (ว่าง = ไม่รับ) — ทั้งหมดหรือไม่มีเลย"""
    todo, errors = [], []
    for line_id, raw in received.items():
        if (raw or "").strip() == "":
            continue
        try:
            todo.append((line_id, parse_qty(raw)))
        except ValueError as exc:
            errors.append(str(exc))
    if not errors and not todo:
        errors.append("ยังไม่ได้กรอกจำนวนที่รับ")
    if errors:
        return errors
    with txn(db):
        try:
            r = _require_status(db, rfq_id, "sent")
        except ValueError as exc:
            return [str(exc)]
        plan = []
        for line_id, qty in todo:
            ln = db.execute("SELECT l.*, i.name_th FROM rfq_lines l JOIN items i ON i.id=l.item_id WHERE l.id=? AND l.rfq_id=?", (line_id, rfq_id)).fetchone()
            if ln is None:
                errors.append("ไม่พบรายการในใบขอราคา")
            elif qty > ln["qty"] - ln["received_qty"]:
                errors.append(f"{ln['name_th']}: เกินจำนวนที่ค้างรับ ({ln['qty'] - ln['received_qty']:,})")
            else:
                plan.append((ln, qty))
        if errors:
            return errors
        for ln, qty in plan:
            ledger.receive(db, ln["item_id"], qty, user_id=user_id, ref_type="rfq", ref_id=rfq_id, note=r["number"])
            db.execute("UPDATE rfq_lines SET received_qty = received_qty + ? WHERE id=?", (qty, ln["id"]))
        if db.execute("SELECT COUNT(*) FROM rfq_lines WHERE rfq_id=? AND received_qty < qty", (rfq_id,)).fetchone()[0] == 0:
            db.execute("UPDATE rfqs SET status='received', closed_at=datetime('now','localtime') WHERE id=?", (rfq_id,))
    return []


def close(db, rfq_id, reason: str) -> None:
    if not (reason or "").strip():
        raise ValueError("ต้องระบุเหตุผลที่ปิดใบขอราคา")
    with txn(db):
        _require_status(db, rfq_id, "sent")
        db.execute("UPDATE rfqs SET status='closed', note=?, closed_at=datetime('now','localtime') WHERE id=?", (reason.strip()[:300], rfq_id))
