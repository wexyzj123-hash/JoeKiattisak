"""envstore/views/inspections.py — ตรวจตู้ (เปิดจาก QR), รายการ/รายละเอียดผลตรวจ, SV ยืนยัน, ปุ่มขอเบิก"""
from __future__ import annotations

from datetime import date

from flask import Blueprint, abort, current_app, flash, g, redirect, render_template, request

from .. import cabinets, inspections, requisitions
from ..db import get_db
from ..ledger import ascii_int
from ..security import permission_required

bp = Blueprint("inspections", __name__)


@bp.route("/inspect/<code>", methods=["GET", "POST"])
@permission_required("inspect.submit")
def inspect(code):
    db = get_db()
    cab = db.execute("SELECT * FROM cabinets WHERE lower(code)=lower(?) AND active=1", (code,)).fetchone()
    if cab is None:
        abort(404)
    token = request.values.get("t", "")
    if not cabinets.token_valid(db, current_app.config["SECRET_KEY"], cab, token, date.today()):
        return render_template("inspect_denied.html", cab=cab), 403
    std = cabinets.standard(db, cab["id"])
    from .. import requisitions as _rq
    refill = _rq.pending_refill(db, cab["id"])
    if request.method == "POST":
        f = request.form
        counts = {s["item_id"]: f.get(f"cnt_{s['item_id']}", "") for s in std}
        conds = {s["item_id"]: f.get(f"cond_{s['item_id']}", "") for s in std}
        iid, errors = inspections.submit(db, cab["id"], g.user["id"], counts, conds, f.getlist("checks"), f.get("note", ""))
        if errors:
            for e in errors:
                flash(e)
        else:
            flash("ส่งผลตรวจแล้ว — รอหัวหน้า (SV) ยืนยัน (ส่งใหม่ได้ก่อนที่หัวหน้าจะกดยืนยัน)")
            return redirect(f"/inspections/{iid}")
    return render_template("inspect_form.html", refill=refill, cab=cab, std=std, token=token, checks=inspections.checks_for(cab["kind"]), conditions=inspections.CONDITIONS, form=request.form)


@bp.route("/inspections")
@permission_required("store.view")
def index():
    rows = get_db().execute("SELECT s.*, c.code, c.name_th AS cab_name, COALESCE(u.name, s.inspector_name) AS inspector, "
                            "(SELECT COUNT(*) FROM inspection_lines l WHERE l.inspection_id=s.id AND l.counted_qty<l.required_qty) AS n_short "
                            "FROM inspections s JOIN cabinets c ON c.id=s.cabinet_id LEFT JOIN users u ON u.id=s.inspector_id "
                            "WHERE s.status<>'superseded' ORDER BY s.id DESC LIMIT 200").fetchall()
    return render_template("inspections_list.html", rows=rows, status_th={"submitted": "รอ SV ยืนยัน", "confirmed": "ยืนยันแล้ว"})


@bp.route("/inspections/<int:iid>")
@permission_required("store.view")
def detail(iid):
    db = get_db()
    s = inspections.get(db, iid)
    if s is None:
        abort(404)
    req = db.execute("SELECT id, number FROM requisitions WHERE inspection_id=?", (iid,)).fetchone()
    from ..perms import can
    kind = db.execute("SELECT kind FROM cabinets WHERE id=?", (s["cabinet_id"],)).fetchone()
    return render_template("inspection_detail.html", s=s, lines=inspections.lines(db, iid), short=inspections.shortages(db, iid), req=req,
                           checks=inspections.checks_for(kind["kind"] if kind else ""), conditions=inspections.CONDITIONS, can_confirm=s["status"] == "submitted" and inspections.can_confirm(g.user, s["cab_unit"]),
                           can_request=s["status"] != "superseded" and can(g.user, "inspect.submit"),
                           howto=__import__("envstore.appsettings", fromlist=["x"]).get(db, "withdraw_howto"), can_reopen=s["status"] == "confirmed" and can(g.user, "inspect.reopen"), events=inspections.events(db, iid))


@bp.route("/inspections/<int:iid>/confirm", methods=["POST"])
@permission_required("inspect.confirm")
def confirm(iid):
    errors = inspections.confirm(get_db(), iid, g.user)
    for e in errors:
        flash(e)
    if not errors:
        flash("ยืนยันผลตรวจแล้ว — ผลถูกล็อก")
    return redirect(f"/inspections/{iid}")


@bp.route("/inspections/<int:iid>/reopen", methods=["POST"])
@permission_required("inspect.reopen")
def reopen(iid):
    errors = inspections.reopen(get_db(), iid, g.user, request.form.get("reason", ""))
    for e in errors:
        flash(e)
    if not errors:
        flash("เปิดผลตรวจเพื่อแก้ไขแล้ว — ผู้ตรวจส่งใหม่ได้ และ SV ต้องยืนยันอีกครั้ง")
    return redirect(f"/inspections/{iid}")


@bp.route("/inspections/<int:iid>/print")
@permission_required("store.view")
def print_sheet(iid):
    db = get_db()
    s = inspections.get(db, iid)
    if s is None:
        abort(404)
    kind = db.execute("SELECT kind FROM cabinets WHERE id=?", (s["cabinet_id"],)).fetchone()
    return render_template("inspection_print.html", s=s, lines=inspections.lines(db, iid), checks=inspections.checks_for(kind["kind"] if kind else ""), conditions=inspections.CONDITIONS,
                           confirmer=db.execute("SELECT name FROM users WHERE id=?", (s["confirmed_by"],)).fetchone() if s["confirmed_by"] else None)


@bp.route("/inspections/<int:iid>/request", methods=["POST"])
@permission_required("inspect.submit")
def request_items(iid):
    db = get_db()
    s = inspections.get(db, iid)
    if s is None or s["status"] == "superseded":
        flash("ขอเบิกจากผลตรวจฉบับนี้ไม่ได้")
        return redirect(f"/inspections/{iid}" if s else "/inspections")
    rid = requisitions.ensure_for_inspection(db, iid, g.user["id"])
    if rid:
        from .. import notify
        notify.push(db, notify.roles(db, "storekeeper"), f"ใบขอเบิกใหม่จากตู้ {s['code']}", f"/requisitions/{rid}", f"req-new-{rid}", teams=True)
        flash("สร้างใบขอเบิกแล้ว")
        return redirect(f"/requisitions/{rid}")
    flash("ไม่มีของที่ขาด จึงไม่ต้องขอเบิก")
    return redirect(f"/inspections/{iid}")
