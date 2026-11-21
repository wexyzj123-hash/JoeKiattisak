"""envstore/cabdash.py — แดชบอร์ดรวมสถานะทุกตู้ และ Control List (ระเบียบ 7.7.2)"""
from __future__ import annotations

import io
from datetime import date

from openpyxl import Workbook
from openpyxl.styles import Font

from . import cabinets, reminders
from .rfq_export import put_text

MONTHS_TH = ("เม.ย.", "พ.ค.", "มิ.ย.", "ก.ค.", "ส.ค.", "ก.ย.", "ต.ค.", "พ.ย.", "ธ.ค.", "ม.ค.", "ก.พ.", "มี.ค.")


def matrix(db, period: str, plant: str = "", today: date | None = None) -> dict:
    today = today or date.today()
    due = reminders.due_day(db)
    cabs = db.execute("SELECT * FROM cabinets WHERE active=1 AND (?='' OR plant=?) ORDER BY code", (plant, plant)).fetchall()
    item_ids, rows = [], []
    for c in cabs:
        for r in db.execute("SELECT item_id FROM cabinet_items WHERE cabinet_id=?", (c["id"],)):
            if r[0] not in item_ids:
                item_ids.append(r[0])
    order = {r["id"]: (r["sort"], r["id"]) for r in db.execute("SELECT id, sort FROM items")}
    item_ids.sort(key=lambda i: order[i])
    names = {r["id"]: r["name_th"] for r in db.execute("SELECT id, name_th FROM items")}
    for c in cabs:
        s = db.execute("SELECT * FROM inspections WHERE cabinet_id=? AND period=? AND status<>'superseded' ORDER BY id DESC LIMIT 1", (c["id"], period)).fetchone()
        cells, short_n = {}, 0
        if s:
            for l in db.execute("SELECT l.*, i.consumable FROM inspection_lines l JOIN items i ON i.id=l.item_id WHERE inspection_id=?", (s["id"],)):
                if l["counted_qty"] < l["required_qty"]:
                    state, short_n = "short", short_n + 1
                elif l["condition"] in ("damaged", "missing"):
                    state = "damaged"
                else:
                    state = "ok"
                cells[l["item_id"]] = {"counted": l["counted_qty"], "required": l["required_qty"], "state": state}
        overdue = s is None and period == cabinets.period_of(today) and today.day > due
        status = ("เกินกำหนด" if overdue else "ยังไม่ส่ง") if s is None else (f"ขาด {short_n} รายการ" if short_n else "ครบ")
        rows.append({"cab": c, "inspection": s, "cells": cells, "short_n": short_n, "overdue": overdue, "status": status,
                     "level": "gray" if s is None and not overdue else ("bad" if overdue or short_n else "ok"),
                     "confirmed": bool(s and s["status"] == "confirmed")})
    return {"period": period, "items": [{"id": i, "name": names[i].split(" ")[0]} for i in item_ids], "rows": rows}


def kpis(db, today: date | None = None) -> dict:
    today = today or date.today()
    m = matrix(db, cabinets.period_of(today), today=today)
    return {"total": len(m["rows"]), "short": sum(1 for r in m["rows"] if r["short_n"]), "overdue": sum(1 for r in m["rows"] if r["overdue"]),
            "inspected": sum(1 for r in m["rows"] if r["inspection"]),
            "await_confirm": db.execute("SELECT COUNT(*) FROM inspections s JOIN cabinets c ON c.id=s.cabinet_id WHERE s.status='submitted' AND s.period=? AND c.active=1", (cabinets.period_of(today),)).fetchone()[0],
            "open_req": db.execute("SELECT COUNT(*) FROM requisitions WHERE status='open'").fetchone()[0]}


def fiscal_year_of(d: date) -> int:
    return d.year if d.month >= 4 else d.year - 1


def control_list(db, fy: int) -> list[dict]:
    months = [f"{fy}-{m:02d}" if m >= 4 else f"{fy + 1}-{m:02d}" for m in (4, 5, 6, 7, 8, 9, 10, 11, 12, 1, 2, 3)]
    out = []
    for it in db.execute("SELECT * FROM items WHERE active=1 ORDER BY sort, id"):
        cells = []
        for p in months:
            insp = db.execute("SELECT COUNT(DISTINCT s.cabinet_id) FROM inspections s JOIN inspection_lines l ON l.inspection_id=s.id "
                              "WHERE s.period=? AND s.status<>'superseded' AND l.item_id=?", (p, it["id"])).fetchone()[0]
            orders = db.execute("SELECT COUNT(DISTINCT r.id) FROM rfqs r JOIN rfq_lines l ON l.rfq_id=r.id WHERE substr(r.created_at,1,7)=? AND l.item_id=? AND r.status<>'cancelled'", (p, it["id"])).fetchone()[0]
            cells.append({"period": p, "inspected": insp, "ordered": orders})
        out.append({"item": it, "cells": cells})
    return out


def matrix_xlsx(m: dict) -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.title = "สถานะตู้"
    head = ["ตู้", "ชื่อ", "โรงงาน"] + [i["name"] for i in m["items"]] + ["ตรวจล่าสุด", "สถานะ"]
    for c, h in enumerate(head, 1):
        put_text(ws, 1, c, h).font = Font(bold=True)
    for r, row in enumerate(m["rows"], 2):
        vals = [row["cab"]["code"], row["cab"]["name_th"], row["cab"]["plant"]]
        for it in m["items"]:
            cell = row["cells"].get(it["id"])
            vals.append(f"{cell['counted']}/{cell['required']}" if cell else "")
        vals += [row["inspection"]["submitted_at"][:10] if row["inspection"] else "", row["status"]]
        for c, v in enumerate(vals, 1):
            put_text(ws, r, c, v)
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def control_xlsx(db, fy: int) -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.title = "Control List"
    ws["A1"] = f"รายการควบคุมอุปกรณ์ฉุกเฉิน (Emergency Equipment Control List) ปีงบประมาณ {fy + 543}"
    ws["A1"].font = Font(bold=True, size=13)
    ws.cell(row=3, column=1, value="รายการ"), ws.cell(row=3, column=2, value="Max"), ws.cell(row=3, column=3, value="Min")
    for k, mname in enumerate(MONTHS_TH):
        ws.cell(row=3, column=4 + k * 2, value=f"{mname} ตรวจ")
        ws.cell(row=3, column=5 + k * 2, value=f"{mname} สั่งซื้อ")
    for r, row in enumerate(control_list(db, fy), 4):
        it = row["item"]
        put_text(ws, r, 1, it["name_th"]); ws.cell(row=r, column=2, value=it["max_qty"]); ws.cell(row=r, column=3, value=it["min_qty"] if it["min_qty"] is not None else "-")
        for k, c in enumerate(row["cells"]):
            ws.cell(row=r, column=4 + k * 2, value=c["inspected"] or ""); ws.cell(row=r, column=5 + k * 2, value=c["ordered"] or "")
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()
