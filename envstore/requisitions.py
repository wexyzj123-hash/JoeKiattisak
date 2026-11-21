"""envstore/requisitions.py — ใบขอเบิก: สร้างจากของที่ขาดในผลตรวจ → นัดรับ/จ่ายของ → ยืนยันเติมของ"""
from __future__ import annotations

from datetime import date, datetime

from . import inspections, ledger, notify
from .ledger import parse_qty, txn

STATUS_TH = {"open": "รอจ่ายของ", "issued": "จ่ายของแล้ว", "confirmed": "เติมของเรียบร้อย", "cancelled": "ยกเลิก"}


def _number(db, today=None) -> str:
    today = today or date.today()
    key = f"rq-{today:%y%m}"
    db.execute("INSERT INTO doc_counters(key, n) VALUES(?, 0) ON CONFLICT(key) DO NOTHING", (key,))
    db.execute("UPDATE doc_counters SET n = n + 1 WHERE key=?", (key,))
    return f"RQ-{today:%y%m}-{db.execute('SELECT n FROM doc_counters WHERE key=?', (key,)).fetchone()[0]:04d}"


def ensure_for_inspection(db, inspection_id: int, user_id):
    with txn(db):
        row = db.execute("SELECT id, status FROM requisitions WHERE inspection_id=?", (inspection_id,)).fetchone()
        s = inspections.get(db, inspection_id)
        short = inspections.shortages(db, inspection_id)
        if row and row["status"] != "cancelled":
            return row[0]
        if row:                                                               # ถูกยกเลิกตอนส่วนกลางเปิดผลตรวจ → ยืนยันใหม่ = เปิดใบเดิมใหม่ตามผลล่าสุด
            if s is None or s["status"] == "superseded" or not short:
                return None
            db.execute("DELETE FROM requisition_lines WHERE requisition_id=?", (row["id"],))
            for x in short:
                db.execute("INSERT INTO requisition_lines(requisition_id, item_id, qty_needed, reason) VALUES(?,?,?,?)", (row["id"], x["item_id"], x["qty"], x["reason"]))
            db.execute("UPDATE requisitions SET status='open', issued_at=NULL, issued_by=NULL, pickup_at=NULL WHERE id=?", (row["id"],))
            return row["id"]
        if s is None or s["status"] == "superseded" or not short:
            return None
        rid = db.execute("INSERT INTO requisitions(number, cabinet_id, inspection_id) VALUES(?,?,?)", (_number(db), s["cabinet_id"], inspection_id)).lastrowid
        for x in short:
            db.execute("INSERT INTO requisition_lines(requisition_id, item_id, qty_needed, reason) VALUES(?,?,?,?)", (rid, x["item_id"], x["qty"], x["reason"]))
        return rid


def get(db, rid):
    return db.execute("SELECT r.*, c.code, c.name_th AS cab_name, c.unit AS cab_unit, i.inspector_id FROM requisitions r JOIN cabinets c ON c.id=r.cabinet_id "
                      "JOIN inspections i ON i.id=r.inspection_id WHERE r.id=?", (rid,)).fetchone()


def lines(db, rid):
    return db.execute("SELECT l.*, i.name_th, i.unit FROM requisition_lines l JOIN items i ON i.id=l.item_id WHERE l.requisition_id=? ORDER BY l.id", (rid,)).fetchall()


def set_pickup(db, rid: int, when: str, user_id) -> list[str]:
    try:
        dt = datetime.fromisoformat((when or "").strip())
    except ValueError:
        return ["วัน-เวลานัดรับไม่ถูกต้อง"]
    with txn(db):
        r = get(db, rid)
        if r is None or r["status"] not in ("open", "issued"):
            return ["ตั้งนัดรับไม่ได้ในสถานะปัจจุบัน"]
        db.execute("UPDATE requisitions SET pickup_at=? WHERE id=?", (dt.strftime("%Y-%m-%d %H:%M"), rid))
        who = [r["inspector_id"]] if r["inspector_id"] else []
        who += notify.unit_users(db, r["cab_unit"], "supervisor")
        notify.push(db, who, f"นัดรับอุปกรณ์ ใบขอเบิก {r['number']}: {dt:%d/%m/%Y %H:%M}", f"/requisitions/{rid}", f"req-pickup-{rid}-{dt:%Y%m%d%H%M}")
    return []


def issue(db, rid: int, qtys: dict, *, user_id) -> list[str]:
    todo, errors = [], []
    for line_id, raw in qtys.items():
        if (raw or "").strip() == "":
            continue
        try:
            todo.append((line_id, parse_qty(raw)))
        except ValueError as exc:
            errors.append(str(exc))
    if not errors and not todo:
        errors.append("ยังไม่ได้กรอกจำนวนที่จ่าย")
    if errors:
        return errors
    with txn(db):
        r = get(db, rid)
        if r is None or r["status"] not in ("open",):
            return ["จ่ายของไม่ได้ในสถานะปัจจุบันของใบขอเบิก"]
        plan, avail = [], {}
        for line_id, qty in todo:
            ln = db.execute("SELECT l.*, i.name_th FROM requisition_lines l JOIN items i ON i.id=l.item_id WHERE l.id=? AND l.requisition_id=?", (line_id, rid)).fetchone()
            if ln is None:
                errors.append("ไม่พบรายการในใบขอเบิก")
                continue
            have = avail.setdefault(ln["item_id"], ledger.balance(db, ln["item_id"]))
            if qty > ln["qty_needed"] - ln["qty_issued"]:
                errors.append(f"{ln['name_th']}: เกินจำนวนที่ขอเบิกค้างอยู่ ({ln['qty_needed'] - ln['qty_issued']:,})")
            elif qty > have:
                errors.append(f"{ln['name_th']}: ของในสโตร์ไม่พอ (คงเหลือ {have:,}) — จ่ายเท่าที่มีได้")
            else:
                avail[ln["item_id"]] = have - qty
                plan.append((ln, qty))
        if errors:
            return errors
        for ln, qty in plan:
            ledger.issue(db, ln["item_id"], qty, user_id=user_id, note=r["number"], to_whom=r["code"])
            db.execute("UPDATE requisition_lines SET qty_issued = qty_issued + ? WHERE id=?", (qty, ln["id"]))
        if db.execute("SELECT COUNT(*) FROM requisition_lines WHERE requisition_id=? AND qty_issued < qty_needed", (rid,)).fetchone()[0] == 0:
            db.execute("UPDATE requisitions SET status='issued', issued_at=datetime('now','localtime') WHERE id=?", (rid,))
        db.execute("UPDATE requisitions SET issued_by=? WHERE id=?", (user_id, rid))
    return []


def can_confirm_restock(r, actor) -> bool:
    """ผู้ยืนยันการเติมของ: แอดมิน / ผู้ตรวจต้นทาง / ผู้ตรวจหรือ SV ของหน่วยงานเดียวกับตู้ — และต้องไม่ใช่คนที่จ่ายของใบนี้ (แยกหน้าที่)"""
    if actor["role"] == "admin":
        return True
    if r["issued_by"] is not None and r["issued_by"] == actor["id"]:
        return False
    if r["inspector_id"] is not None and r["inspector_id"] == actor["id"]:
        return True
    return actor["role"] in ("inspector", "supervisor") and bool((actor["unit"] or "").strip()) and actor["unit"].strip() == (r["cab_unit"] or "").strip()


def confirm_restock(db, rid: int, actor, accept_partial: bool = False) -> list[str]:
    """actor=None = เรียกจากระบบภายใน (ไม่ตรวจผู้กด); route ส่งผู้ใช้จริงเสมอ"""
    with txn(db):
        r = get(db, rid)
        if r is None or r["status"] not in ("open", "issued"):
            return ["ยืนยันไม่ได้ในสถานะปัจจุบันของใบขอเบิก"]
        if actor is not None and not can_confirm_restock(r, actor):
            return ["คุณยืนยันการเติมของใบนี้ไม่ได้ (ต้องเป็นผู้ตรวจ/หัวหน้าของตู้นี้ และไม่ใช่ผู้จ่ายของ)"]
        issued, needed = db.execute("SELECT COALESCE(SUM(qty_issued),0), COALESCE(SUM(qty_needed),0) FROM requisition_lines WHERE requisition_id=?", (rid,)).fetchone()
        if issued == 0:
            return ["ยังไม่มีการจ่ายของ จึงยืนยันการเติมของไม่ได้"]
        if issued < needed and not accept_partial:
            return ["ยังจ่ายของไม่ครบตามที่ขอ — ถ้ารับทราบว่าส่วนที่ค้างจะไม่ถูกจ่ายในใบนี้ ให้ติ๊ก «รับทราบว่ายังไม่ครบ» แล้วกดยืนยันอีกครั้ง"]
        db.execute("UPDATE requisitions SET status='confirmed', confirmed_by=?, confirmed_at=datetime('now','localtime') WHERE id=?", (actor["id"] if actor is not None else None, rid))
    return []
