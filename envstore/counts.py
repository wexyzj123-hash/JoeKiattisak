"""envstore/counts.py — นับสต็อกประจำเดือน: เทียบกับยอดในระบบ แล้วปรับส่วนต่างพร้อมเหตุผล"""
from __future__ import annotations

from . import ledger


def record_count(db, entries: dict, *, reasons: dict, user_id, count_date: str, expected: dict | None = None):
    """entries: item_id → ข้อความจำนวนที่นับได้ (ว่าง = ไม่ได้นับ) — ถ้ามีข้อผิดพลาดแม้ข้อเดียว ไม่บันทึกอะไรเลย"""
    todo, errors = [], []
    names = {r["id"]: r["name_th"] for r in db.execute("SELECT id, name_th FROM items")}
    for item_id, raw in entries.items():
        if (raw or "").strip() == "":
            continue
        name = names.get(item_id)
        if name is None:
            errors.append("ไม่พบรายการอุปกรณ์")
            continue
        try:
            counted = ledger.parse_qty(raw, allow_zero=True)
        except ValueError as exc:
            errors.append(f"{name}: {exc}")
            continue
        todo.append((item_id, name, counted, (reasons.get(item_id) or "").strip()[:300]))
    if not errors and not todo:
        errors.append("ยังไม่ได้กรอกจำนวนที่นับได้")
    if errors:
        return 0, errors
    with ledger.txn(db):
        diffs = []
        for item_id, name, counted, reason in todo:
            system = ledger.balance(db, item_id)
            exp = (expected or {}).get(item_id)
            if exp is not None and exp != system:
                errors.append(f"{name}: ยอดในระบบเปลี่ยนไปแล้ว (ที่เห็น {exp:,} → ตอนนี้ {system:,}) กรุณาโหลดหน้านับใหม่")
                continue
            diff = counted - system
            if diff != 0 and not reason:
                errors.append(f"{name}: จำนวนไม่ตรงกับระบบ ({system:,} → {counted:,}) ต้องระบุเหตุผล")
            diffs.append((item_id, system, counted, diff, reason))
        if errors:
            return 0, errors
        count_id = db.execute("INSERT INTO stock_counts(count_date, user_id) VALUES(?,?)", (count_date, user_id)).lastrowid
        for item_id, system, counted, diff, reason in diffs:
            mid = None
            if diff != 0:
                mid = ledger._write(db, item_id, "count_adjust", diff, user_id=user_id, ref_type="count", ref_id=count_id, reason=reason)
            db.execute("INSERT INTO stock_count_lines(count_id, item_id, system_qty, counted_qty, movement_id) VALUES(?,?,?,?,?)",
                       (count_id, item_id, system, counted, mid))
    return count_id, []
