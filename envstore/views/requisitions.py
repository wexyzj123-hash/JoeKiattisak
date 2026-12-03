"""envstore/views/requisitions.py — ใบขอเบิก"""
from __future__ import annotations

from flask import Blueprint, abort, flash, g, redirect, render_template, request

import io

from .. import appsettings, requisitions
from ..db import get_db
from ..ledger import ascii_int
import os

from ..security import login_required, permission_required

bp = Blueprint("requisitions", __name__)


@bp.route("/requisitions")
@permission_required("store.view")
def index():
    """ส่วนกลาง (req.manage) เห็นทุกใบ; ผู้ตรวจ/หัวหน้าเห็นเฉพาะใบของหน่วยงานตนเอง พร้อมรายการที่ต้องมาเบิก"""
    from ..perms import can
    db = get_db()
    central = can(g.user, "req.manage") or g.user["role"] in ("admin", "viewer")
    q = ("SELECT r.*, c.code, c.unit AS cab_unit, (SELECT COUNT(*) FROM requisition_lines l WHERE l.requisition_id=r.id) AS n_lines, "
         "(SELECT group_concat(substr(i.name_th, 1, instr(i.name_th || ' ', ' ') - 1) || ' ' || l.qty_needed, ', ') FROM requisition_lines l JOIN items i ON i.id=l.item_id WHERE l.requisition_id=r.id) AS what "
         "FROM requisitions r JOIN cabinets c ON c.id=r.cabinet_id WHERE r.status<>'cancelled'" + ("" if central else " AND c.unit=? ") + " ORDER BY r.id DESC LIMIT 200")
    rows = db.execute(q, () if central else ((g.user["unit"] or "").strip(),)).fetchall()
    return render_template("requisitions_list.html", rows=rows, status_th=requisitions.STATUS_TH, central=central, howto=appsettings.get(db, "withdraw_howto"))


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
    from flask import current_app
    return render_template("requisition_detail.html", r=r, lines=ls, bals=bals, status_th=requisitions.STATUS_TH, howto=appsettings.get(db, "withdraw_howto"),
                           can_manage=can(g.user, "req.manage"), can_confirm=can(g.user, "req.confirm"),
                           slip_t=requisitions.slip_token(current_app.config["SECRET_KEY"], r["id"], r["number"]))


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


@bp.route("/requisitions/<int:rid>/prepare", methods=["POST"])
@permission_required("req.manage")
def prepare(rid):
    _exists(rid)
    q = {ascii_int(k[4:]): v for k, v in request.form.items() if k.startswith("iss_") and ascii_int(k[4:]) is not None}
    return _go(rid, requisitions.prepare(get_db(), rid, q, request.form.get("pickup_at", ""), user_id=g.user["id"]),
               "ยืนยันการเตรียมของแล้ว — ตัดสต็อกและแจ้ง SV ของหน่วยงานนั้น (แอป+อีเมล) พร้อมวันมารับของ")


def _slip_or_404(rid):
    from flask import current_app
    db = get_db()
    r = requisitions.get(db, rid)
    if r is None or not requisitions.slip_ok(current_app.config["SECRET_KEY"], r, request.values.get("t", "")):
        abort(404)
    return db, r


@bp.route("/slip/<int:rid>")
@login_required
def slip(rid):
    """บิลจ่ายของเฉพาะใบ: พิมพ์ได้ มี QR; ผู้มารับสแกนแล้วกด «ยืนยันรับของ»"""
    import qrcode
    import qrcode.image.svg
    from flask import current_app
    from ..perms import can
    db, r = _slip_or_404(rid)
    configured = appsettings.get(db, "public_url") or os.environ.get("ENVSTORE_URL", "").rstrip("/")
    base = configured or ((request.host_url or "/").rstrip("/") + (current_app.config.get("URL_PREFIX") or ""))
    url = f"{base}/slip/{rid}?t={request.values.get('t', '')}"
    buf = io.BytesIO()
    qrcode.make(url, image_factory=qrcode.image.svg.SvgPathImage, box_size=10).save(buf)
    forms_svg = ""
    tpl = appsettings.get(db, "forms_req_prefill_url")
    if tpl:                                                      # QR ไป Microsoft Forms ฟอร์มที่ 2 สำหรับผู้ที่ไม่มีบัญชีระบบ (เติมเลขที่ใบเบิก+รหัสให้แล้ว)
        from urllib.parse import quote
        furl = tpl.replace("{REQ}", quote(r["number"], safe="")).replace("{TOKEN}", quote(requisitions.slip_token(current_app.config["SECRET_KEY"], r["id"], r["number"]), safe=""))
        fb = io.BytesIO()
        qrcode.make(furl, image_factory=qrcode.image.svg.SvgPathImage, box_size=10).save(fb)
        forms_svg = fb.getvalue().decode("utf-8").split("?>", 1)[-1]
    return render_template("slip.html", r=r, lines=requisitions.lines(db, rid), t=request.values.get("t", ""), svg=buf.getvalue().decode("utf-8").split("?>", 1)[-1], forms_svg=forms_svg,
                           can_receive=can(g.user, "req.confirm") and r["status"] == "issued" and not r["received_at"] and requisitions.can_confirm_restock(r, g.user),
                           howto=appsettings.get(db, "withdraw_howto"))


@bp.route("/slip/<int:rid>/receive", methods=["POST"])
@permission_required("req.confirm")
def slip_receive(rid):
    db, r = _slip_or_404(rid)
    errors = requisitions.receive(db, rid, g.user)
    for e in errors:
        flash(e)
    if not errors:
        flash("ยืนยันรับของแล้ว — นำของไปเติมที่ตู้ แล้วสแกน QR ที่ตู้เพื่อกดยืนยันเติมของ")
    return redirect(f"/slip/{rid}?t={request.form.get('t', '')}")
