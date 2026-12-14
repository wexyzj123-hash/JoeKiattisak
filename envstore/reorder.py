"""envstore/reorder.py — รายการที่ต้องขอราคา: คงเหลือ ≤ Min (Min "-" = 0), จำนวน = Max − คงเหลือ − ที่ขอไว้แล้วแต่ยังไม่ได้รับ"""
from __future__ import annotations

from . import ledger
from .items import effective_min, list_items


def on_order(db) -> dict[int, int]:
    rows = db.execute("SELECT l.item_id, SUM(l.qty - l.received_qty) FROM rfq_lines l JOIN rfqs r ON r.id=l.rfq_id "
                      "WHERE r.status IN ('draft','sent') GROUP BY l.item_id").fetchall()
    return {r[0]: max(0, r[1]) for r in rows}


def suggestions(db) -> list[dict]:
    bals, ordered, out = ledger.balances(db), on_order(db), []
    for it in list_items(db):
        bal, mn = bals.get(it["id"], 0), effective_min(it)
        if bal > mn:
            continue
        pending = ordered.get(it["id"], 0)
        qty = it["max_qty"] - bal - pending
        if qty <= 0:
            continue
        if bal <= 0:
            reason = "หมด"
        elif bal == mn:
            reason = f"ถึง Min ({bal:,} / Min {mn:,})"
        else:
            reason = f"ต่ำกว่า Min ({bal:,} / Min {mn:,})"
        out.append({"item_id": it["id"], "name_th": it["name_th"], "unit": it["unit"], "spec": it["spec"], "balance": bal,
                    "min": mn, "max": it["max_qty"], "on_order": pending, "qty": qty, "reason": reason})
    return out
