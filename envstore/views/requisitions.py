"""envstore/views/requisitions.py — ใบขอเบิก"""
from __future__ import annotations

from flask import Blueprint, abort, flash, g, redirect, render_template, request

from .. import requisitions
from ..db import get_db
from ..ledger import ascii_int
from ..security import permission_required

bp = Blueprint("requisitions", __name__)


@bp.route("/requisitions")
@permission_required("store.view")
def index():
    rows = get_db().execute("SELECT r.*, c.code, (SELECT COUNT(*) FROM requisition_lines l WHERE l.requisition_id=r.id) AS n_lines "
                            "FROM requisitions r JOIN cabinets c ON c.id=r.cabinet_id ORDER BY r.id DESC LIMIT 200").fetchall()
    return render_template("requisitions_list.html", rows=rows, status_th=requisitions.STATUS_TH)


@bp.route("/requisitions/<int:rid>")
@permission_required("store.view")
def detail(rid):
    db = get_db()
    r = requisitions.get(db, rid)
    if r is None:
        abort(404)
    from ..perms import can
    from .. import ledger
    ls = requisitions.lines(db, rid)
    bals = {l["item_id"]: ledger.balance(db, l["item_id"]) for l in ls}
    return render_template("requisition_detail.html", r=r, lines=ls, bals=bals, status_th=requisitions.STATUS_TH,
                           can_manage=can(g.user, "req.manage"), can_confirm=can(g.user, "req.confirm"))


def _go(rid, errors, ok):
    for e in errors:
        flash(e)
    if not errors:
        flash(ok)
    return redirect(f"/requisitions/{rid}")


def _exists(rid):
    if requisitions.get(get_db(), rid) is None:
        abort(404)


@bp.route("/requisitions/<int:rid>/pickup", methods=["POST"])
@permission_required("req.manage")
def pickup(rid):
    _exists(rid)
    return _go(rid, requisitions.set_pickup(get_db(), rid, request.form.get("pickup_at", ""), g.user["id"]), "บันทึกนัดรับแล้ว")


@bp.route("/requisitions/<int:rid>/issue", methods=["POST"])
@permission_required("req.manage")
def issue(rid):
    _exists(rid)
    q = {ascii_int(k[4:]): v for k, v in request.form.items() if k.startswith("iss_") and ascii_int(k[4:]) is not None}
    return _go(rid, requisitions.issue(get_db(), rid, q, user_id=g.user["id"]), "จ่ายของและตัดสต็อกแล้ว")


@bp.route("/requisitions/<int:rid>/confirm", methods=["POST"])
@permission_required("req.confirm")
def confirm(rid):
    _exists(rid)
    return _go(rid, requisitions.confirm_restock(get_db(), rid, g.user, bool(request.form.get("accept_partial"))), "ยืนยันว่าเติมของเรียบร้อยแล้ว")
