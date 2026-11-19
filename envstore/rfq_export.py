"""envstore/rfq_export.py — ส่งออกรายการขอราคาเป็น Excel (ไม่มีคอลัมน์ราคา)"""
from __future__ import annotations

import io

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font

from . import rfq
from .fmt import th_date


def safe_cell(value) -> str:
    text = "" if value is None else str(value)
    return "'" + text if text[:1] in ("=", "+", "-", "@") else text


def to_xlsx(db, rfq_id: int) -> bytes:
    r = rfq.get(db, rfq_id)
    wb = Workbook()
    ws = wb.active
    ws.title = "ขอราคา"
    ws["A1"], ws["A1"].font = "รายการขอราคา (Request for Quotation)", Font(bold=True, size=14)
    ws["A2"], ws["B2"] = "เลขที่", safe_cell(r["number"])
    ws["A3"], ws["B3"] = "วันที่", th_date(r["created_at"])
    ws["A4"], ws["B4"] = "ถึง (ผู้ขาย/Maker)", safe_cell(r["supplier"])
    head = ["ลำดับ", "รายการ", "ข้อกำหนด", "ชนิด/ยี่ห้อที่ต้องการ", "จำนวน", "หน่วย", "เหตุผล"]
    for c, h in enumerate(head, 1):
        cell = ws.cell(row=6, column=c, value=h)
        cell.font = Font(bold=True)
    for i, ln in enumerate(rfq.lines(db, rfq_id), 1):
        row = [i, safe_cell(ln["name_th"]), safe_cell(ln["spec"]), safe_cell(ln["brand_wanted"]), ln["qty"], safe_cell(ln["unit"]), safe_cell(ln["reason"])]
        for c, v in enumerate(row, 1):
            ws.cell(row=6 + i, column=c, value=v).alignment = Alignment(wrap_text=True, vertical="top")
    for col, w in zip("ABCDEFG", (8, 34, 40, 30, 10, 10, 30)):
        ws.column_dimensions[col].width = w
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()
