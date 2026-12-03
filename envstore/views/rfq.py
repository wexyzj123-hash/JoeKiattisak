"""envstore/views/rfq.py — รายการขอราคา"""
from __future__ import annotations

from flask import Blueprint, Response, abort, flash, g, redirect, render_template, request

from .. import deletion, items, ledger, reorder, rfq, rfq_export
from ..ledger import ascii_int
from ..db import get_db
from ..security import permission_required

bp = Blueprint("rfq", __name__)


def _get_or_404(db, rfq_id):
    r = rfq.get(db, rfq_id)
    if r is None:
        abort(404)
    return r


@bp.route("/rfq")
@permission_required("store.view")
def index():
    rows = get_db().execute("SELECT r.*, (SELECT COUNT(*) FROM rfq_lines l WHERE l.rfq_id=r.id) AS n_lines FROM rfqs r ORDER BY r.id DESC LIMIT 200").fetchall()
    from ..perms import can
    return render_template("rfq_list.html", rows=rows, status_th=rfq.STATUS_TH, can_rfq=can(g.user, "rfq.manage"))


@bp.route("/rfq/suggest")
@permission_required("rfq.manage")
def suggest():
    return render_template("rfq_suggest.html", rows=reorder.suggestions(get_db()))


@bp.route("/rfq/new", methods=["POST"])
@permission_required("rfq.manage")
def new():
    try:
        rid = rfq.create_from_suggestions(get_db(), user_id=g.user["id"])
    except ValueError as exc:
        flash(str(exc))
        return redirect("/rfq/suggest")
    flash("สร้างรายการขอราคาแล้ว (ร่าง) — ใส่ชนิด/ยี่ห้อที่ต้องการแล้วกด «ทำเครื่องหมายส่งขอราคาแล้ว»")
    return redirect(f"/rfq/{rid}")


@bp.route("/rfq/<int:rfq_id>")
@permission_required("store.view")
def detail(rfq_id):
    db = get_db()
    r = _get_or_404(db, rfq_id)
    return render_template("rfq_detail.html", r=r, lines=rfq.lines(db, rfq_id), status_th=rfq.STATUS_TH,
                           addable=[i for i in items.list_items(db)] if r["status"] == "draft" else [])


def _act(rfq_id, fn, ok_msg):
    db = get_db()
    _get_or_404(db, rfq_id)
    try:
        res = fn(db)
        errors = res if isinstance(res, list) else []
    except ValueError as exc:
        errors = [str(exc)]
    for e in errors:
        flash(e)
    if not errors:
        flash(ok_msg)
    return redirect(f"/rfq/{rfq_id}")


@bp.route("/rfq/<int:rfq_id>/lines", methods=["POST"])
@permission_required("rfq.manage")
def save_lines(rfq_id):
    f = request.form
    ids = [i for i in (ascii_int(x) for x in f.getlist("line_id")) if i is not None]
    ups = [{"line_id": i, "brand_wanted": f.get(f"brand_{i}", ""), "spec": f.get(f"spec_{i}", ""), "qty": f.get(f"qty_{i}", "")} for i in ids]
    if f.get("remove"):
        rm = f.get("remove", "")

        def _save_then_remove(db):
            errs = rfq.update_lines(db, rfq_id, ups)                  # เก็บการแก้ไขที่ยังไม่บันทึกก่อนลบ
            if errs:
                return errs
            rfq.remove_line(db, rfq_id, ascii_int(rm) or 0)
            return []
        return _act(rfq_id, _save_then_remove, "ลบรายการแล้ว (การแก้ไขอื่นถูกบันทึกไว้)")
    if f.get("add_item_id"):
        return _act(rfq_id, lambda db: rfq.add_line(db, rfq_id, ascii_int(f["add_item_id"]) or 0, f.get("add_qty", "")), "เพิ่มรายการแล้ว")
    return _act(rfq_id, lambda db: rfq.update_lines(db, rfq_id, ups), "บันทึกแล้ว")


@bp.route("/rfq/<int:rfq_id>/send", methods=["POST"])
@permission_required("rfq.manage")
def send(rfq_id):
    return _act(rfq_id, lambda db: rfq.mark_sent(db, rfq_id, request.form.get("supplier", "")), "ทำเครื่องหมายส่งขอราคาแล้ว")


@bp.route("/rfq/<int:rfq_id>/cancel", methods=["POST"])
@permission_required("rfq.manage")
def cancel(rfq_id):
    return _act(rfq_id, lambda db: rfq.cancel(db, rfq_id), "ยกเลิกใบขอราคาแล้ว")


@bp.route("/rfq/<int:rfq_id>/receive", methods=["POST"])
@permission_required("rfq.manage")
def receive(rfq_id):
    received = {ascii_int(k[4:]): v for k, v in request.form.items() if k.startswith("rcv_") and ascii_int(k[4:]) is not None}
    return _act(rfq_id, lambda db: rfq.receive_lines(db, rfq_id, received, user_id=g.user["id"]), "รับของเข้าสโตร์แล้ว")


@bp.route("/rfq/<int:rfq_id>/close", methods=["POST"])
@permission_required("rfq.manage")
def close(rfq_id):
    return _act(rfq_id, lambda db: rfq.close(db, rfq_id, request.form.get("reason", "")), "ปิดใบขอราคาแล้ว")


@bp.route("/rfq/<int:rfq_id>/export.xlsx")
@permission_required("store.view")
def export(rfq_id):
    db = get_db()
    r = _get_or_404(db, rfq_id)
    return Response(rfq_export.to_xlsx(db, rfq_id), mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    headers={"Content-Disposition": f'attachment; filename="{r["number"]}.xlsx"'})


@bp.route("/rfq/<int:rfq_id>/print")
@permission_required("store.view")
def print_view(rfq_id):
    db = get_db()
    return render_template("rfq_print.html", r=_get_or_404(db, rfq_id), lines=rfq.lines(db, rfq_id))


@bp.route("/rfq/<int:rfq_id>/delete", methods=["POST"])
@permission_required("rfq.manage")
def delete(rfq_id):
    action, msg = deletion.delete_rfq(get_db(), rfq_id)
    if action == "missing":
        abort(404)
    flash(msg)
    return redirect("/rfq" if action == "deleted" else f"/rfq/{rfq_id}")
