"""envstore/reminders.py — สร้างการแจ้งเตือนตามเวลา (รันซ้ำได้ ไม่สร้างซ้ำ เพราะมี dedupe_key)"""
from __future__ import annotations

from datetime import date, datetime, timedelta

from . import cabinets, notify


def due_day(db) -> int:
    row = db.execute("SELECT value FROM app_settings WHERE key='inspection_due_day'").fetchone()
    try:
        return min(28, max(1, int(row[0]))) if row else 7
    except ValueError:
        return 7


def run(db, today: date | None = None) -> int:
    today = today or date.today()
    period, dd, made = cabinets.period_of(today), due_day(db), 0
    store = notify.roles(db, "storekeeper")
    for cab in db.execute("SELECT * FROM cabinets WHERE active=1 AND EXISTS (SELECT 1 FROM cabinet_items ci WHERE ci.cabinet_id=cabinets.id)"):
        if db.execute("SELECT 1 FROM inspections WHERE cabinet_id=? AND period=? AND status<>'superseded'", (cab["id"], period)).fetchone():
            continue
        who = notify.unit_users(db, cab["unit"], "inspector", "supervisor")
        if today.day <= dd:
            made += notify.push(db, who, f"ถึงรอบตรวจตู้ {cab['code']} (งวด {period}) — กรุณาตรวจภายในวันที่ {dd}", "/inspections", f"insp-due-{cab['id']}-{period}")
        else:
            made += notify.push(db, who + store, f"ตู้ {cab['code']} เลยกำหนดตรวจงวด {period} แล้ว", "/cabinets", f"insp-overdue-{cab['id']}-{period}")
    cutoff = (datetime.combine(today, datetime.min.time()) - timedelta(days=1)).strftime("%Y-%m-%d %H:%M:%S")
    for s in db.execute("SELECT s.id, c.code, c.unit FROM inspections s JOIN cabinets c ON c.id=s.cabinet_id WHERE s.status='submitted' AND c.active=1 AND s.submitted_at < ?", (cutoff,)):
        made += notify.push(db, notify.unit_users(db, s["unit"], "supervisor"), f"ผลตรวจตู้ {s['code']} ค้างรอยืนยันเกิน 1 วัน", f"/inspections/{s['id']}", f"sv-wait-{s['id']}")
    tomorrow = (today + timedelta(days=1)).isoformat()
    for r in db.execute("SELECT r.id, r.number, r.pickup_at, c.unit, i.inspector_id FROM requisitions r JOIN cabinets c ON c.id=r.cabinet_id "
                        "JOIN inspections i ON i.id=r.inspection_id WHERE r.status IN ('open','issued') AND substr(r.pickup_at,1,10)=?", (tomorrow,)):
        who = notify.unit_users(db, r["unit"], "supervisor") + store + ([r["inspector_id"]] if r["inspector_id"] else [])
        made += notify.push(db, who, f"พรุ่งนี้มารับอุปกรณ์ ใบขอเบิก {r['number']} เวลา {r['pickup_at'][11:]}", f"/requisitions/{r['id']}", f"pickup-eve-{r['id']}-{tomorrow}")
    return made
