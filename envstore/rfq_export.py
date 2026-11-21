"""envstore/rfq_export.py — ส่งออกรายการขอราคาเป็น Excel (ไม่มีคอลัมน์ราคา)"""
from __future__ import annotations

import io

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font

from . import rfq
from .fmt import th_date


def safe_cell(value):
    """ข้อความล้วน: ตัดอักขระควบคุมนำหน้า (tab/CR) — สูตรกันที่ put_text (บังคับชนิดข้อความ) ไม่ใช้เครื่องหมาย ' ให้เห็น"""
    return value if not isinstance(value, str) else value.lstrip("\t\r\n\x00")


def put_text(ws, row: int, col: int, value):
    """เขียนค่าลงเซลล์; ข้อความทุกชนิดถูกบังคับเป็น string (data_type='s') จึงไม่ถูกตีความเป็นสูตรแม้ขึ้นต้นด้วย = + - @"""
    cell = ws.cell(row=row, column=col)
    value = safe_cell(value)
    cell.value = value
    if isinstance(value, str):
        cell.data_type = "s"
    return cell


def to_xlsx(db, rfq_id: int) -> bytes:
    r = rfq.get(db, rfq_id)
    wb = Workbook()
    ws = wb.active
    ws.title = "ขอราคา"
    ws["A1"], ws["A1"].font = "รายการขอราคา (Request for Quotation)", Font(bold=True, size=14)
    ws["A2"], ws["A3"], ws["A4"] = "เลขที่", "วันที่", "ถึง (ผู้ขาย/Maker)"
    put_text(ws, 2, 2, r["number"]); put_text(ws, 3, 2, th_date(r["created_at"])); put_text(ws, 4, 2, r["supplier"])
    head = ["ลำดับ", "รายการ", "ข้อกำหนด", "ชนิด/ยี่ห้อที่ต้องการ", "จำนวน", "หน่วย", "เหตุผล"]
    for c, h in enumerate(head, 1):
        cell = ws.cell(row=6, column=c, value=h)
        cell.font = Font(bold=True)
    for i, ln in enumerate(rfq.lines(db, rfq_id), 1):
        row = [i, ln["name_th"], ln["spec"], ln["brand_wanted"], ln["qty"], ln["unit"], ln["reason"]]
        for c, v in enumerate(row, 1):
            put_text(ws, 6 + i, c, v).alignment = Alignment(wrap_text=True, vertical="top")
    for col, w in zip("ABCDEFG", (8, 34, 40, 30, 10, 10, 30)):
        ws.column_dimensions[col].width = w
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()
