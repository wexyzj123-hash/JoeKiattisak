"""envstore/formsample.py — สร้างไฟล์ Excel ตัวอย่างหน้าตาเหมือนไฟล์คำตอบที่ Microsoft Forms สร้าง (ID, Start time, Completion time, Email, Name + คำถามของเรา)
ใช้ทดสอบการนำเข้า/โฟลเดอร์ซิงก์ OneDrive โดยยังไม่ต้องมีฟอร์มจริง"""
from __future__ import annotations

import io
from datetime import datetime, timedelta

from . import cabinets, inspections


def build(db, cabinet_code: str, secret: str, employee_id: str = "EMP123", name: str = "ผู้ตรวจตัวอย่าง", now: datetime | None = None) -> bytes:
    from openpyxl import Workbook
    now = now or datetime.now()
    cab = db.execute("SELECT * FROM cabinets WHERE code=? AND active=1", (cabinet_code,)).fetchone()
    if not cab:
        raise ValueError("ไม่พบตู้นี้")
    std = cabinets.standard(db, cab["id"])
    head = ["ID", "Start time", "Completion time", "Email", "Name", "รหัสพนักงาน", "ชื่อ-นามสกุล", "ตู้ที่ตรวจ", "รหัสยืนยันจาก QR"]
    row = [1, (now - timedelta(minutes=3)).strftime("%Y-%m-%d %H:%M:%S"), now.strftime("%Y-%m-%d %H:%M:%S"), "anonymous", "",
           f"{employee_id} — {name}", name, cab["code"], cabinets.current_token(db, secret, cab, now.date())]
    for s in std:
        head.append(f"{s['name_th']} ({s['unit']})")
        row.append(s["required_qty"])
        if not s["consumable"]:
            head.append(f"สภาพ{s['name_th']}")
            row.append("ปกติ")
    head += ["องค์ประกอบมาตรฐาน", "หมายเหตุ"]
    row += [";".join(label for _, label in inspections.CHECKS), "ตัวอย่างทดสอบ"]
    wb = Workbook()
    ws = wb.active
    ws.append(head)
    ws.append(row)
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def workbook_template(db) -> bytes:
    """ไฟล์ Excel เปล่าที่มีตาราง «Responses» หัวคอลัมน์ตรงกับชื่อคำถามของฟอร์ม — ใช้เป็นปลายทางของ Power Automate («Add a row into a table»)"""
    from openpyxl import Workbook
    from openpyxl.utils import get_column_letter
    from openpyxl.worksheet.table import Table, TableStyleInfo
    head = ["ResponseId", "Completion time", "รหัสพนักงาน", "ชื่อ-นามสกุล", "ตู้ที่ตรวจ", "รหัสยืนยันจาก QR"]
    for r in db.execute("SELECT name_th, unit, consumable FROM items WHERE active=1 ORDER BY sort, id"):
        head.append(f"{r['name_th']} ({r['unit']})")
        if not r["consumable"]:
            head.append(f"สภาพ{r['name_th']}")
    head += ["องค์ประกอบมาตรฐาน", "หมายเหตุ"]
    wb = Workbook()
    ws = wb.active
    ws.title = "Responses"
    ws.append(head)
    ws.append([None] * len(head))
    t = Table(displayName="Responses", ref=f"A1:{get_column_letter(len(head))}2")
    t.tableStyleInfo = TableStyleInfo(name="TableStyleMedium2", showRowStripes=True)
    ws.add_table(t)
    for i in range(1, len(head) + 1):
        ws.column_dimensions[get_column_letter(i)].width = 22
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()
