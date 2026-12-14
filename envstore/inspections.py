"""envstore/inspections.py — ตรวจตู้รายเดือน: ส่งผล (ส่งใหม่ได้จนกว่า SV ยืนยัน), SV ยืนยัน = ล็อกผล"""
from __future__ import annotations

from datetime import date

from . import cabinets, notify
from .ledger import MAX_QTY, ascii_int, txn

CHECKS = (("sign", "ป้ายบ่งชี้ชัดเจน"), ("phone", "เบอร์โทรฉุกเฉินติดอยู่"), ("docs", "กล่องเอกสารครบ"),
          ("body", "ตัวตู้/ประตูปกติ"), ("wheel", "ล้อตู้ล็อกอยู่ / ตู้เคลื่อนที่ได้"), ("area", "พื้นที่รอบตู้โล่ง"))
# ถังทราย: ใช้คีย์เดียวกับตู้ แต่ข้อความตรงกับสิ่งที่ตรวจที่ถัง (ป้ายบอกชื่อ / สภาพถัง / พื้นที่รอบถัง)
SAND_CHECKS = (("sign", "ป้ายบอกชื่อถังทรายชัดเจน"), ("body", "สภาพถังปกติ (ไม่แตก/ไม่ชำรุด/มีฝาปิด)"), ("area", "พื้นที่รอบถังโล่ง"))


def checks_for(kind: str):
    return SAND_CHECKS if kind == "sandbin" else CHECKS


CONDITIONS = {"ok": "ปกติ", "damaged": "ชำรุด", "missing": "ไม่มีในตู้"}


def submit(db, cabinet_id: int, user_id, counts: dict, conditions: dict, checks, note: str, today: date | None = None, *,
           source: str = "web", employee_id: str = "", inspector_name: str = "", submitted_at: str | None = None, audit_flag: int = 0):
    today = today or date.today()
    cab = db.execute("SELECT * FROM cabinets WHERE id=? AND active=1", (cabinet_id,)).fetchone()
    if cab is None:
        return 0, ["ไม่พบตู้นี้หรือตู้ถูกปิดใช้งาน"]
    std = cabinets.standard(db, cabinet_id)
    if not std:
        return 0, ["ตู้นี้ยังไม่มีรายการมาตรฐาน — แจ้งผู้ดูแลระบบ"]
    errors, lines = [], []
    for s in std:
        n = ascii_int(counts.get(s["item_id"], ""))
        if n is None or n > MAX_QTY:
            errors.append(f"{s['name_th']}: กรอกจำนวนเป็นจำนวนเต็มตั้งแต่ 0 ถึง {MAX_QTY:,}")
            continue
        cond = ""
        if not s["consumable"]:
            cond = conditions.get(s["item_id"], "")
            if cond not in CONDITIONS:
                errors.append(f"{s['name_th']}: ต้องระบุสภาพ (ปกติ/ชำรุด/ไม่มีในตู้)")
                continue
            if cond == "missing" and n >= s["required_qty"]:
                errors.append(f"{s['name_th']}: ระบุว่า «ไม่มีในตู้» แต่จำนวนที่นับได้ไม่ต่ำกว่ามาตรฐาน — ตรวจสอบอีกครั้ง")
                continue
        lines.append((s["item_id"], s["required_qty"], n, cond))
    valid = {k for k, _ in CHECKS}
    ch = [c for c in (checks or []) if c in valid]
    note = (note or "").strip()
    if len(note) > 500:
        errors.append("หมายเหตุยาวเกิน 500 ตัวอักษร")
    if errors:
        return 0, errors
    period = cabinets.period_of(today)
    with txn(db):
        if db.execute("SELECT 1 FROM inspections WHERE cabinet_id=? AND period=? AND status='confirmed'", (cabinet_id, period)).fetchone():
            return 0, ["งวดนี้หัวหน้า (SV) ยืนยันผลตรวจแล้ว — ส่งใหม่ไม่ได้ ติดต่อส่วนกลางหากต้องแก้ไข"]
        old = db.execute("SELECT r.id, (SELECT COALESCE(SUM(qty_issued),0) FROM requisition_lines l WHERE l.requisition_id=r.id) AS issued "
                         "FROM requisitions r JOIN inspections s ON s.id=r.inspection_id WHERE s.cabinet_id=? AND s.period=? AND s.status='submitted'", (cabinet_id, period)).fetchall()
        if any(r["issued"] > 0 for r in old):
            return 0, ["ผลตรวจฉบับก่อนมีใบขอเบิกที่จ่ายของไปแล้ว — ส่งใหม่ไม่ได้ ติดต่อส่วนกลาง"]
        for r in old:
            db.execute("UPDATE requisitions SET status='cancelled' WHERE id=? AND status='open'", (r["id"],))
        db.execute("UPDATE inspections SET status='superseded' WHERE cabinet_id=? AND period=? AND status='submitted'", (cabinet_id, period))
        iid = db.execute("INSERT INTO inspections(cabinet_id, period, inspector_id, checks, note, source, employee_id, inspector_name, audit_flag, submitted_at) "
                         "VALUES(?,?,?,?,?,?,?,?,?,COALESCE(?, datetime('now','localtime')))",
                         (cabinet_id, period, user_id, ",".join(ch), note, source, employee_id[:20], inspector_name[:100], audit_flag, submitted_at)).lastrowid
        for item_id, req, n, cond in lines:
            db.execute("INSERT INTO inspection_lines(inspection_id, item_id, required_qty, counted_qty, condition) VALUES(?,?,?,?,?)", (iid, item_id, req, n, cond))
        notify.push(db, notify.unit_users(db, cab["unit"], "supervisor"), f"ผลตรวจตู้ {cab['code']} รอยืนยัน", f"/inspections/{iid}", f"insp-submitted-{iid}")
        from . import requisitions
        rid = requisitions.ensure_for_inspection(db, iid, user_id)               # ตรวจเสร็จ → ของขาดทำใบเบิกอัตโนมัติ + แจ้งส่วนกลางให้จัดเตรียมของ
        if rid:
            short = shortages(db, iid)
            names = ", ".join(f"{x['name_th'].split(' ')[0]} {x['qty']:,}" for x in short[:6])
            notify.push(db, notify.roles(db, "storekeeper", "admin"), f"ใบเบิกอัตโนมัติ ตู้ {cab['code']}: {names} — กรุณาเตรียมของและกดยืนยัน", f"/requisitions/{rid}", f"req-new-{rid}", teams=True)
    return iid, []


def lines(db, inspection_id):
    return db.execute("SELECT l.*, i.name_th, i.unit, i.consumable FROM inspection_lines l JOIN items i ON i.id=l.item_id WHERE l.inspection_id=? ORDER BY i.sort, i.id", (inspection_id,)).fetchall()


def shortages(db, inspection_id) -> list[dict]:
    out = []
    for l in lines(db, inspection_id):
        if l["counted_qty"] < l["required_qty"]:
            out.append({"item_id": l["item_id"], "name_th": l["name_th"], "unit": l["unit"], "qty": l["required_qty"] - l["counted_qty"],
                        "reason": "ชำรุด/ไม่มี" if l["condition"] in ("damaged", "missing") else "ขาด"})
    return out


def get(db, inspection_id):
    return db.execute("SELECT s.*, c.code, c.name_th AS cab_name, c.unit AS cab_unit, c.plant, COALESCE(u.name, s.inspector_name) AS inspector FROM inspections s "
                      "JOIN cabinets c ON c.id=s.cabinet_id LEFT JOIN users u ON u.id=s.inspector_id WHERE s.id=?", (inspection_id,)).fetchone()


def can_confirm(user, cab_unit: str) -> bool:
    if user is None:
        return False
    if user["role"] == "admin":
        return True
    return user["role"] == "supervisor" and bool((user["unit"] or "").strip()) and user["unit"].strip() == (cab_unit or "").strip()


def confirm(db, inspection_id: int, user) -> list[str]:
    from . import requisitions
    with txn(db):
        s = get(db, inspection_id)
        if s is None:
            return ["ไม่พบผลตรวจ"]
        if not can_confirm(user, s["cab_unit"]):
            return ["คุณไม่มีสิทธิ์ยืนยันผลตรวจของตู้นี้ (ต้องเป็นหัวหน้าของหน่วยงานเดียวกับตู้)"]
        if s["status"] != "submitted":
            return ["ผลตรวจนี้ยืนยันแล้วหรือถูกแทนที่ด้วยฉบับใหม่"]
        if user["role"] != "admin" and s["inspector_id"] is not None and s["inspector_id"] == user["id"]:
            return ["ยืนยันผลตรวจของตัวเองไม่ได้ — ต้องให้หัวหน้าอีกคนในหน่วยงานยืนยัน"]
        db.execute("UPDATE inspections SET status='confirmed', confirmed_by=?, confirmed_at=datetime('now','localtime') WHERE id=?", (user["id"], inspection_id))
        db.execute("INSERT INTO inspection_events(inspection_id, kind, user_id) VALUES(?,?,?)", (inspection_id, "confirmed", user["id"]))
        if s["inspector_id"]:
            notify.push(db, [s["inspector_id"]], f"หัวหน้ายืนยันผลตรวจตู้ {s['code']} แล้ว", f"/inspections/{inspection_id}", f"insp-confirmed-{inspection_id}")
        rid = requisitions.ensure_for_inspection(db, inspection_id, user["id"])
        if rid:
            notify.push(db, notify.roles(db, "storekeeper"), f"ใบขอเบิกใหม่จากตู้ {s['code']}", f"/requisitions/{rid}", f"req-new-{rid}", teams=True)
    return []


def reopen(db, inspection_id: int, user, reason: str) -> list[str]:
    """ส่วนกลางเปิดผลตรวจที่ SV ยืนยันแล้วกลับเป็น «รอยืนยัน» เพื่อให้ส่งใหม่/ยืนยันใหม่ — ต้องมีเหตุผลและบันทึกประวัติ"""
    from .perms import can
    reason = (reason or "").strip()
    if not can(user, "inspect.reopen"):
        return ["คุณไม่มีสิทธิ์เปิดผลตรวจที่ยืนยันแล้ว"]
    if not reason or len(reason) > 300:
        return ["ต้องระบุเหตุผล (ไม่เกิน 300 ตัวอักษร)"]
    with txn(db):
        s = get(db, inspection_id)
        if s is None or s["status"] != "confirmed":
            return ["เปิดได้เฉพาะผลตรวจที่ยืนยันแล้ว"]
        req = db.execute("SELECT r.id, r.status, (SELECT COALESCE(SUM(qty_issued),0) FROM requisition_lines l WHERE l.requisition_id=r.id) AS issued FROM requisitions r WHERE r.inspection_id=?", (inspection_id,)).fetchone()
        if req and req["issued"] > 0:
            return ["ใบขอเบิกของผลตรวจนี้จ่ายของไปแล้ว — เปิดผลตรวจไม่ได้"]
        if req:
            db.execute("UPDATE requisitions SET status='cancelled' WHERE id=?", (req["id"],))
        db.execute("UPDATE inspections SET status='submitted', confirmed_by=NULL, confirmed_at=NULL WHERE id=?", (inspection_id,))
        db.execute("INSERT INTO inspection_events(inspection_id, kind, user_id, reason) VALUES(?,?,?,?)", (inspection_id, "reopened", user["id"], reason))
        who = ([s["inspector_id"]] if s["inspector_id"] else []) + notify.unit_users(db, s["cab_unit"], "supervisor")
        notify.push(db, who, f"ส่วนกลางเปิดผลตรวจตู้ {s['code']} เพื่อแก้ไข: {reason[:80]}", f"/inspections/{inspection_id}", f"insp-reopen-{inspection_id}-{user['id']}-{len(reason)}")
    return []


def events(db, inspection_id):
    return db.execute("SELECT e.*, u.name AS user_name FROM inspection_events e LEFT JOIN users u ON u.id=e.user_id WHERE e.inspection_id=? ORDER BY e.id", (inspection_id,)).fetchall()


def audit_done(db, inspection_id: int, user, result: str) -> list[str]:
    """บันทึกผลสุ่มตรวจหน้างาน (เทียบกับที่ผู้ตรวจรายงานผ่าน Forms)"""
    result = (result or "").strip()
    if not result or len(result) > 300:
        return ["ต้องบันทึกผลการตรวจหน้างาน (ไม่เกิน 300 ตัวอักษร)"]
    with txn(db):
        cur = db.execute("UPDATE inspections SET audit_flag=2 WHERE id=? AND audit_flag=1", (inspection_id,))
        if cur.rowcount == 0:
            return ["ผลตรวจนี้ไม่อยู่ในรายการรอสุ่มตรวจ"]
        db.execute("INSERT INTO inspection_events(inspection_id, kind, user_id, reason) VALUES(?,?,?,?)", (inspection_id, "audited", user["id"], result))
    return []
