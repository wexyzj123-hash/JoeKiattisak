"""envstore/views/store.py — ยอดคงเหลือสโตร์กลาง, ประวัติ, รับเข้า, จ่ายออก"""
from __future__ import annotations

from flask import Blueprint, abort, flash, g, redirect, render_template, request

from .. import items, ledger
from ..db import get_db
from ..security import permission_required

bp = Blueprint("store", __name__)


def _rows(db):
    bals = ledger.balances(db)
    out = []
    for it in items.list_items(db):
        b = bals.get(it["id"], 0)
        out.append({"item": it, "balance": b, "min": items.effective_min(it), "status": ledger.status(it, b), "bar": ledger.bar(it, b)})
    return out


@bp.route("/store")
@permission_required("store.view")
def index():
    return render_template("store.html", rows=_rows(get_db()))


@bp.route("/store/items/<int:item_id>")
@permission_required("store.view")
def item_history(item_id):
    db = get_db()
    it = db.execute("SELECT * FROM items WHERE id=?", (item_id,)).fetchone()
    if it is None:
        abort(404)
    b = ledger.balance(db, item_id)
    return render_template("item_history.html", item=it, balance=b, status=ledger.status(it, b), moves=ledger.history(db, item_id))


def _move_form(kind: str):
    db = get_db()
    if request.method == "POST":
        try:
            item_id = int(request.form.get("item_id", ""))
            it = db.execute("SELECT * FROM items WHERE id=? AND active=1", (item_id,)).fetchone()
            if it is None:
                raise ValueError("ไม่พบรายการอุปกรณ์")
            qty = ledger.parse_qty(request.form.get("qty"))
            note = (request.form.get("note") or "").strip()[:300]
            if kind == "receive":
                ledger.receive(db, item_id, qty, user_id=g.user["id"], note=note)
                flash(f"รับเข้า {it['name_th']} {qty:,} {it['unit']} แล้ว")
            else:
                ledger.issue(db, item_id, qty, user_id=g.user["id"], note=note, to_whom=(request.form.get("to_whom") or "").strip()[:100])
                flash(f"จ่ายออก {it['name_th']} {qty:,} {it['unit']} แล้ว")
            return redirect(f"/store/{kind}")
        except ledger.InsufficientStock as exc:
            flash(f"จ่ายไม่ได้ — คงเหลือเพียง {exc.balance:,} (ต้องการจ่ายมากกว่าที่มี)")
        except ValueError as exc:
            flash(str(exc))
    bals = ledger.balances(db)
    return render_template("move_form.html", kind=kind, items=items.list_items(db), bals=bals)


@bp.route("/store/receive", methods=["GET", "POST"])
@permission_required("store.move")
def receive():
    return _move_form("receive")


@bp.route("/store/issue", methods=["GET", "POST"])
@permission_required("store.move")
def issue():
    return _move_form("issue")
