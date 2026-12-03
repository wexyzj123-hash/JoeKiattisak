"""envstore/cabinets.py — ตู้อุปกรณ์ฉุกเฉิน, รายการมาตรฐานต่อตู้, โทเคน QR รายงวด"""
from __future__ import annotations

import hashlib
import hmac
import re
from datetime import date

from .ledger import MAX_QTY, ascii_int

DEFAULT_STANDARD = {"พลั่ว": 1, "ผ้าถู": 50, "รองเท้าบูท": 2, "ถุงมือยาง": 4, "ถุงขยะ": 5, "โรลปลั๊กไฟ": 1, "สายยาง": 1, "ไฟฉาย": 1}
CODE_RE = re.compile(r"^[A-Za-z0-9._-]{2,20}$")


def period_of(d: date) -> str:
    return f"{d:%Y-%m}"


def prev_period(d: date) -> str:
    return f"{d.year - 1}-12" if d.month == 1 else f"{d.year}-{d.month - 1:02d}"


def qr_token(secret: str, code: str, period: str, epoch: int = 0) -> str:
    """โทเคน QR ต่อตู้ต่องวด; epoch เพิ่มเมื่อรหัสรั่ว (ผู้ดูแลกด «เปลี่ยนรหัสตู้») → โทเคนเดิมใช้ไม่ได้ทันทีโดยไม่กระทบตู้อื่น"""
    msg = f"{code.lower()}|{period}" + (f"|{int(epoch)}" if epoch else "")
    return hmac.new(str(secret).encode(), msg.encode(), hashlib.sha256).hexdigest()[:12]


PERMANENT = "permanent"                                     # «งวด» พิเศษของ QR ถาวร (ไม่เปลี่ยนทุกเดือน เปลี่ยนเมื่อกด «เปลี่ยนรหัสตู้» เท่านั้น)


def qr_permanent(db) -> bool:
    from . import appsettings
    return appsettings.get(db, "qr_mode") == PERMANENT


def token_ok(secret: str, code: str, token: str, today: date, epoch: int = 0, permanent: bool = False) -> bool:
    token = token or ""
    if not token.isascii():
        return False
    periods = [period_of(today), prev_period(today)] + ([PERMANENT] if permanent else [])      # โหมดถาวร: ยังรับ QR รายเดือนที่พิมพ์ไปแล้ว
    return any(hmac.compare_digest(token, qr_token(secret, code, p, epoch)) for p in periods)


def current_token(db, secret: str, cab, today: date | None = None) -> str:
    """โทเคนที่ใช้พิมพ์ลง QR ตอนนี้: ถาวร หรือรายเดือน ตามค่าตั้ง qr_mode"""
    period = PERMANENT if qr_permanent(db) else period_of(today or date.today())
    return qr_token(secret, cab["code"], period, cab["qr_epoch"])


def token_valid(db, secret: str, cab, token: str, today: date) -> bool:
    return token_ok(secret, cab["code"], token, today, cab["qr_epoch"], permanent=qr_permanent(db))


KINDS = {"cabinet": "ตู้ฉุกเฉิน", "sandbin": "ถังทราย"}
DEFAULT_SAND_QTY = 20


def sand_item(db):
    """รายการกระสอบทรายในรายการอุปกรณ์ (ใช้เป็นรายการเดียวของถังทราย)"""
    return db.execute("SELECT * FROM items WHERE active=1 AND name_th LIKE 'กระสอบทราย%' ORDER BY id LIMIT 1").fetchone()


def create(db, code: str, name: str, plant: str, unit: str, copy_from=None, kind: str = "cabinet", sand_qty=None):
    code, name = (code or "").strip(), (name or "").strip()
    errors = []
    if not CODE_RE.match(code):
        errors.append("รหัสตู้ใช้ตัวอักษรอังกฤษ ตัวเลข . _ - ยาว 2-20 ตัวอักษร")
    elif db.execute("SELECT 1 FROM cabinets WHERE lower(code)=lower(?)", (code,)).fetchone():
        errors.append("รหัสตู้นี้ถูกใช้แล้ว")
    if not name or len(name) > 120:
        errors.append("กรุณากรอกชื่อตู้ (ไม่เกิน 120 ตัวอักษร)")
    if not (unit or "").strip():
        errors.append("กรุณาระบุหน่วยงานของตู้ (ใช้กำหนดหัวหน้า SV ผู้ยืนยัน)")
    if kind not in KINDS:
        errors.append("ประเภทต้องเป็น ตู้ฉุกเฉิน หรือ ถังทราย")
    qty = DEFAULT_SAND_QTY
    if kind == "sandbin":
        if sand_item(db) is None:
            errors.append("ไม่พบรายการ «กระสอบทราย» ในรายการอุปกรณ์ — เพิ่มที่เมนู รายการอุปกรณ์ ก่อน")
        if (str(sand_qty or "").strip()):
            qty = ascii_int(str(sand_qty))
            if qty is None or not 1 <= qty <= MAX_QTY:
                errors.append("จำนวนกระสอบทรายมาตรฐานต้องเป็นจำนวนเต็ม 1 ขึ้นไป")
    if errors:
        return 0, errors
    import sqlite3
    from .ledger import txn
    try:
        with txn(db):
            if kind == "sandbin":
                cid = db.execute("INSERT INTO cabinets(code, name_th, plant, unit, kind) VALUES(?,?,?,?, 'sandbin')", (code, name, (plant or "").strip()[:60], (unit or "").strip()[:100])).lastrowid
                db.execute("INSERT INTO cabinet_items(cabinet_id, item_id, required_qty) VALUES(?,?,?)", (cid, sand_item(db)["id"], qty))
                return cid, []
            return _create_inner(db, code, name, plant, unit, copy_from), []
    except sqlite3.IntegrityError:
        return 0, ["รหัสตู้นี้ถูกใช้แล้ว"]


def _create_inner(db, code, name, plant, unit, copy_from) -> int:
    cid = db.execute("INSERT INTO cabinets(code, name_th, plant, unit) VALUES(?,?,?,?)", (code, name, (plant or "").strip()[:60], (unit or "").strip()[:100])).lastrowid
    if copy_from:
        db.execute("INSERT INTO cabinet_items(cabinet_id, item_id, required_qty) SELECT ?, item_id, required_qty FROM cabinet_items WHERE cabinet_id=?", (cid, copy_from))
    else:
        for prefix, qty in DEFAULT_STANDARD.items():
            row = db.execute("SELECT id FROM items WHERE name_th LIKE ? ORDER BY id LIMIT 1", (prefix + "%",)).fetchone()
            if row:
                db.execute("INSERT INTO cabinet_items(cabinet_id, item_id, required_qty) VALUES(?,?,?)", (cid, row[0], qty))
    return cid


def standard(db, cabinet_id):
    return db.execute("SELECT ci.item_id, ci.required_qty, i.name_th, i.unit, i.consumable, i.spec FROM cabinet_items ci JOIN items i ON i.id=ci.item_id "
                      "WHERE ci.cabinet_id=? AND i.active=1 ORDER BY i.sort, i.id", (cabinet_id,)).fetchall()


def save_standard(db, cabinet_id, raw: dict) -> list[str]:
    """raw: item_id → ข้อความจำนวนมาตรฐาน (ว่าง/0 = ไม่มีรายการนี้ในตู้)"""
    clean, errors = {}, []
    for item_id, text in raw.items():
        if (text or "").strip() == "":
            continue
        n = ascii_int(text)
        if n is None or n > MAX_QTY:
            errors.append(f"จำนวนมาตรฐานต้องเป็นจำนวนเต็มตั้งแต่ 0 ถึง {MAX_QTY:,}")
        elif n > 0:
            clean[item_id] = n
    if errors:
        return errors
    from .ledger import txn
    with txn(db):
        db.execute("DELETE FROM cabinet_items WHERE cabinet_id=?", (cabinet_id,))
        for item_id, n in clean.items():
            db.execute("INSERT INTO cabinet_items(cabinet_id, item_id, required_qty) VALUES(?,?,?)", (cabinet_id, item_id, n))
    return []
