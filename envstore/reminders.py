"""envstore/reminders.py — สร้างการแจ้งเตือนตามเวลา (รันซ้ำได้ ไม่สร้างซ้ำ เพราะมี dedupe_key)"""
from __future__ import annotations

from datetime import date, datetime, timedelta

from . import cabinets, notify


def due_day(db) -> int:
    from . import appsettings
    return appsettings.get_int(db, "inspection_due_day", 1, 28)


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
            made += notify.push(db, who + store, f"ตู้ {cab['code']} เลยกำหนดตรวจงวด {period} แล้ว", "/cabinets", f"insp-overdue-{cab['id']}-{period}", teams=True)
    from . import appsettings, ledger
    admins = notify.roles(db, "admin")
    bals = ledger.balances(db)
    for it in db.execute("SELECT * FROM items WHERE active=1"):
        st = ledger.status(it, bals.get(it["id"], 0))
        if st != "ปกติ":
            made += notify.push(db, store, f"{it['name_th']} {st} (คงเหลือ {bals.get(it['id'], 0):,}) — ตรวจและขอราคา", "/rfq/suggest", f"low-{it['id']}-{st}-{period}", teams=True)
    if today.day >= appsettings.get_int(db, "count_due_day", 1, 28) and not db.execute("SELECT 1 FROM stock_counts WHERE substr(count_date,1,7)=?", (period,)).fetchone():
        made += notify.push(db, store + admins, f"ถึงเวลานับสต็อกกลางประจำเดือน {period} แล้ว", "/store/count", f"count-due-{period}", teams=True)
    if appsettings.get(db, "m365.enabled") == "1" and appsettings.get(db, "m365.tenant_id") and not db.execute(
            "SELECT 1 FROM intake_runs WHERE source='graph' AND status='ok' AND finished_at > datetime('now','localtime','-6 hours')").fetchone():
        made += notify.push(db, admins, "การดึงข้อมูลจาก Microsoft 365 ไม่สำเร็จมานานกว่า 6 ชั่วโมง — ตรวจสอบการเชื่อมต่อ", "/intake", f"m365-stale-{today.isoformat()}", teams=True)
    cutoff = (datetime.combine(today, datetime.min.time()) - timedelta(days=1)).strftime("%Y-%m-%d %H:%M:%S")
    for s in db.execute("SELECT s.id, c.code, c.unit FROM inspections s JOIN cabinets c ON c.id=s.cabinet_id WHERE s.status='submitted' AND c.active=1 AND s.submitted_at < ?", (cutoff,)):
        made += notify.push(db, notify.unit_users(db, s["unit"], "supervisor"), f"ผลตรวจตู้ {s['code']} ค้างรอยืนยันเกิน 1 วัน", f"/inspections/{s['id']}", f"sv-wait-{s['id']}")
    tomorrow = (today + timedelta(days=1)).isoformat()
    for r in db.execute("SELECT r.id, r.number, r.pickup_at, c.unit, i.inspector_id FROM requisitions r JOIN cabinets c ON c.id=r.cabinet_id "
                        "JOIN inspections i ON i.id=r.inspection_id WHERE r.status IN ('open','issued') AND substr(r.pickup_at,1,10)=?", (tomorrow,)):
        who = notify.unit_users(db, r["unit"], "supervisor") + store + ([r["inspector_id"]] if r["inspector_id"] else [])
        made += notify.push(db, who, f"พรุ่งนี้มารับอุปกรณ์ ใบขอเบิก {r['number']} เวลา {r['pickup_at'][11:]}", f"/requisitions/{r['id']}", f"pickup-eve-{r['id']}-{tomorrow}")
    return made
