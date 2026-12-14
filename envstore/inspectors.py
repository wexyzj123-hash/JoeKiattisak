"""envstore/inspectors.py — ทะเบียนผู้มีสิทธิ์ตรวจ (ใช้ยืนยันตัวตนของผู้กรอก Microsoft Forms แบบไม่ล็อกอิน)"""
from __future__ import annotations

import csv
import io
import re

EMP_RE = re.compile(r"^[A-Za-z0-9._-]{3,20}$")
MAX_IMPORT_ROWS = 2000


def upsert(db, employee_id: str, name: str, unit: str, active: int = 1, email: str = "") -> str | None:
    employee_id, name, unit, email = (employee_id or "").strip(), (name or "").strip(), (unit or "").strip(), (email or "").strip()
    if not EMP_RE.match(employee_id):
        return "รหัสพนักงานใช้ตัวอักษรอังกฤษ ตัวเลข . _ - ยาว 3-20 ตัวอักษร"
    if not name or len(name) > 100 or len(unit) > 100:
        return "ชื่อต้องไม่ว่าง (ไม่เกิน 100 ตัวอักษร) และหน่วยงานไม่เกิน 100 ตัวอักษร"
    from .accounts import valid_email
    if not valid_email(email):
        return "รูปแบบอีเมลไม่ถูกต้อง"
    db.execute("INSERT INTO inspectors(employee_id, name, unit, active, email) VALUES(?,?,?,?,?) ON CONFLICT(employee_id) DO UPDATE SET name=excluded.name, unit=excluded.unit, active=excluded.active, "
               "email=CASE WHEN excluded.email<>'' THEN excluded.email ELSE inspectors.email END", (employee_id, name, unit, active, email[:200]))
    return None


def import_csv(db, data: bytes) -> tuple[int, list[str]]:
    """CSV (UTF-8) หัวคอลัมน์ employee_id,name,unit — ทั้งไฟล์หรือไม่มีเลยถ้ามีแถวผิด"""
    if len(data) > 1_000_000:
        return 0, ["ไฟล์ใหญ่เกิน 1 MB"]
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError:
        return 0, ["ไฟล์ต้องเป็น CSV แบบ UTF-8"]
    rows = list(csv.DictReader(io.StringIO(text)))
    if not rows or not {"employee_id", "name"} <= set(rows[0].keys()):
        return 0, ["ต้องมีหัวคอลัมน์ employee_id,name (และ unit ถ้ามี)"]
    if len(rows) > MAX_IMPORT_ROWS:
        return 0, [f"เกิน {MAX_IMPORT_ROWS:,} แถว"]
    errors = []
    for i, r in enumerate(rows, 2):                                    # ตรวจทุกแถวก่อน แล้วค่อยบันทึกทีเดียว
        emp, name = (r.get("employee_id") or "").strip(), (r.get("name") or "").strip()
        unit = (r.get("unit") or "").strip()
        from .accounts import valid_email
        if not EMP_RE.match(emp) or not name or len(name) > 100 or len(unit) > 100 or not valid_email((r.get("email") or "").strip()):
            errors.append(f"แถว {i}: รหัสพนักงานหรือชื่อไม่ถูกต้อง")
    if errors:
        return 0, errors[:20]
    from .ledger import txn
    with txn(db):
        for r in rows:
            upsert(db, r["employee_id"], r["name"], r.get("unit", ""), email=r.get("email", ""))
    return len(rows), []


def find(db, employee_id: str):
    return db.execute("SELECT * FROM inspectors WHERE employee_id=?", ((employee_id or "").strip(),)).fetchone()
