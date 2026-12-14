"""envstore/dash.py — สรุปสำหรับหน้าแรก (ส่วนสโตร์กลาง; ส่วนตู้ฉุกเฉินมาในเฟส 2)"""
from __future__ import annotations

from . import items, ledger


def summary(db) -> dict:
    bals = ledger.balances(db)
    rows = []
    for it in items.list_items(db):
        b = bals.get(it["id"], 0)
        rows.append({"item": it, "name_th": it["name_th"], "unit": it["unit"], "balance": b, "min": items.effective_min(it),
                     "max": it["max_qty"], "status": ledger.status(it, b), "bar": ledger.bar(it, b)})
    low = sorted((r for r in rows if r["status"] != "ปกติ"), key=lambda r: (r["balance"] / max(r["min"], 1), r["name_th"]))
    recent = db.execute("SELECT m.*, i.name_th, i.unit FROM movements m JOIN items i ON i.id=m.item_id ORDER BY m.id DESC LIMIT 8").fetchall()
    return {"item_count": len(rows), "at_min_count": sum(1 for r in rows if r["status"] != "ปกติ"),
            "out_count": sum(1 for r in rows if r["balance"] == 0),
            "open_rfq_count": db.execute("SELECT COUNT(*) FROM rfqs WHERE status IN ('draft','sent')").fetchone()[0],
            "low_items": low[:5], "recent_movements": recent}
