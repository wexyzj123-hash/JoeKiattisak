"""envstore/deletion.py — ลบข้อมูลโดยผู้ดูแลระบบอย่างปลอดภัย
หลักการ: ลบจริงเฉพาะที่ไม่มีประวัติอ้างถึง; ถ้ามีประวัติ (ผลตรวจ/ใบเบิก/บัญชีสต็อกที่แก้ย้อนหลังไม่ได้) → ปิดใช้งานแทน เพื่อไม่ให้ประวัติเสียหาย"""
from __future__ import annotations

from .ledger import txn


def _count(db, sql: str, args=()) -> int:
    return db.execute(sql, args).fetchone()[0]


def cabinet_blockers(db, cid: int) -> list[str]:
    out = []
    n = _count(db, "SELECT COUNT(*) FROM inspections WHERE cabinet_id=?", (cid,))
    if n:
        out.append(f"มีผลตรวจ {n} รายการ")
    n = _count(db, "SELECT COUNT(*) FROM requisitions WHERE cabinet_id=?", (cid,))
    if n:
        out.append(f"มีใบเบิก {n} ใบ")
    code = db.execute("SELECT code FROM cabinets WHERE id=?", (cid,)).fetchone()
    if code and _count(db, "SELECT COUNT(*) FROM intake_rows WHERE lower(cabinet_code)=lower(?)", (code[0],)):
        out.append("มีแถวนำเข้าจาก Forms อ้างถึง")
    return out


def delete_cabinet(db, cid: int) -> tuple[str, str]:
    """คืน (action, ข้อความ) โดย action = deleted | archived | missing"""
    with txn(db):
        cab = db.execute("SELECT * FROM cabinets WHERE id=?", (cid,)).fetchone()
        if cab is None:
            return "missing", "ไม่พบตู้นี้"
        blockers = cabinet_blockers(db, cid)
        if blockers:
            db.execute("UPDATE cabinets SET active=0 WHERE id=?", (cid,))
            return "archived", f"ลบ {cab['code']} ไม่ได้เพราะ{' และ'.join(blockers)} (ต้องเก็บประวัติ) จึงปิดใช้งานแทน — ไม่แสดงในแดชบอร์ดและไม่เตือนให้ตรวจ"
        db.execute("DELETE FROM cabinet_items WHERE cabinet_id=?", (cid,))
        db.execute("DELETE FROM cabinets WHERE id=?", (cid,))
        return "deleted", f"ลบ {cab['code']} แล้ว"


def item_blockers(db, item_id: int) -> list[str]:
    out = []
    for label, sql in (("บัญชีสต็อก", "SELECT COUNT(*) FROM movements WHERE item_id=?"), ("ผลตรวจตู้", "SELECT COUNT(*) FROM inspection_lines WHERE item_id=?"),
                       ("ใบเบิก", "SELECT COUNT(*) FROM requisition_lines WHERE item_id=?"), ("ใบขอราคา", "SELECT COUNT(*) FROM rfq_lines WHERE item_id=?"),
                       ("การนับสต็อก", "SELECT COUNT(*) FROM stock_count_lines WHERE item_id=?")):
        n = _count(db, sql, (item_id,))
        if n:
            out.append(f"มี{label} {n} รายการ")
    return out


def delete_item(db, item_id: int) -> tuple[str, str]:
    with txn(db):
        it = db.execute("SELECT * FROM items WHERE id=?", (item_id,)).fetchone()
        if it is None:
            return "missing", "ไม่พบรายการนี้"
        blockers = item_blockers(db, item_id)
        if blockers:
            db.execute("UPDATE items SET active=0 WHERE id=?", (item_id,))
            return "archived", f"ลบ «{it['name_th']}» ไม่ได้เพราะ{' และ'.join(blockers)} (ต้องเก็บประวัติ) จึงปิดใช้งานแทน"
        db.execute("DELETE FROM cabinet_items WHERE item_id=?", (item_id,))
        db.execute("DELETE FROM items WHERE id=?", (item_id,))
        return "deleted", f"ลบ «{it['name_th']}» แล้ว"


def delete_inspector(db, row_id: int) -> tuple[str, str]:
    with txn(db):
        r = db.execute("SELECT * FROM inspectors WHERE id=?", (row_id,)).fetchone()
        if r is None:
            return "missing", "ไม่พบรายชื่อนี้"
        db.execute("DELETE FROM inspectors WHERE id=?", (row_id,))
        return "deleted", f"ลบ {r['employee_id']} {r['name']} ออกจากทะเบียนแล้ว (ผลตรวจที่เคยส่งยังอยู่ครบ)"


def delete_rfq(db, rfq_id: int) -> tuple[str, str]:
    """ลบได้เฉพาะใบขอราคาที่ยังเป็นฉบับร่าง (ยังไม่ส่ง/ไม่มีการรับของ)"""
    with txn(db):
        r = db.execute("SELECT * FROM rfqs WHERE id=?", (rfq_id,)).fetchone()
        if r is None:
            return "missing", "ไม่พบใบขอราคา"
        if r["status"] != "draft":
            return "blocked", "ลบได้เฉพาะใบขอราคาฉบับร่าง — ใบที่ส่งแล้วต้องเก็บไว้เป็นหลักฐาน (ใช้ «ยกเลิก» หรือ «ปิด» แทน)"
        db.execute("DELETE FROM rfq_lines WHERE rfq_id=?", (rfq_id,))
        db.execute("DELETE FROM rfqs WHERE id=?", (rfq_id,))
        return "deleted", f"ลบใบขอราคา {r['number']} แล้ว"
