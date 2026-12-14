"""envstore/views/cabinets.py — ผู้ดูแลจัดการตู้, รายการมาตรฐาน, QR"""
from __future__ import annotations

import io
from datetime import date

from flask import Blueprint, abort, current_app, flash, redirect, render_template, request

from .. import appsettings, cabinets, deletion, items
from ..db import get_db
from ..ledger import ascii_int
from ..security import permission_required

bp = Blueprint("cabinets_admin", __name__)


@bp.route("/admin/cabinets")
@permission_required("cabinets.manage")
def index():
    db = get_db()
    rows = db.execute("SELECT c.*, (SELECT COUNT(*) FROM cabinet_items ci WHERE ci.cabinet_id=c.id) AS n_items FROM cabinets c ORDER BY c.code").fetchall()
    return render_template("cabinets_admin.html", rows=rows, kinds=cabinets.KINDS, sand=cabinets.sand_item(db), sand_default=cabinets.DEFAULT_SAND_QTY)


@bp.route("/admin/cabinets", methods=["POST"])
@permission_required("cabinets.manage")
def create():
    db, f = get_db(), request.form
    kind = f.get("kind", "cabinet")
    cid, errors = cabinets.create(db, f.get("code"), f.get("name_th"), f.get("plant"), f.get("unit"), copy_from=ascii_int(f.get("copy_from", "")) or None,
                                  kind=kind, sand_qty=f.get("sand_qty") if kind == "sandbin" else None)
    for e in errors:
        flash(e)
    if cid:
        flash(("เพิ่มถังทรายแล้ว — ตรวจจำนวนกระสอบทรายมาตรฐานด้านล่าง" if kind == "sandbin" else "เพิ่มตู้แล้ว — ตรวจรายการมาตรฐานของตู้ด้านล่าง"))
        return redirect(f"/admin/cabinets/{cid}")
    return redirect("/admin/cabinets")


@bp.route("/admin/cabinets/<int:cid>", methods=["GET", "POST"])
@permission_required("cabinets.manage")
def edit(cid):
    db = get_db()
    cab = db.execute("SELECT * FROM cabinets WHERE id=?", (cid,)).fetchone()
    if cab is None:
        abort(404)
    if request.method == "POST":
        f = request.form
        name, unit = (f.get("name_th") or "").strip(), (f.get("unit") or "").strip()[:100]
        sand = cabinets.sand_item(db)
        raw = {i["id"]: f.get(f"req_{i['id']}", "") for i in items.list_items(db) if cab["kind"] != "sandbin" or (sand and i["id"] == sand["id"])}
        errors = []
        if not name or len(name) > 120:
            errors.append("กรุณากรอกชื่อตู้ (ไม่เกิน 120 ตัวอักษร)")
        if not unit:
            errors.append("กรุณาระบุหน่วยงานของตู้")
        if not errors:
            from ..ledger import txn
            with txn(db):
                errors = cabinets.save_standard(db, cid, raw)
                if not errors:
                    db.execute("UPDATE cabinets SET name_th=?, plant=?, unit=?, active=? WHERE id=?", (name, (f.get("plant") or "").strip()[:60], unit, 1 if f.get("active") else 0, cid))
        if errors:
            for e in errors:
                flash(e)
        else:
            flash("บันทึกแล้ว")
        return redirect(f"/admin/cabinets/{cid}")
    cur = {r["item_id"]: r["required_qty"] for r in db.execute("SELECT item_id, required_qty FROM cabinet_items WHERE cabinet_id=?", (cid,))}
    sand = cabinets.sand_item(db)
    shown = [i for i in items.list_items(db) if cab["kind"] != "sandbin" or (sand and i["id"] == sand["id"])]
    return render_template("cabinet_edit.html", cab=cab, items=shown, cur=cur, blockers=deletion.cabinet_blockers(db, cid), kinds=cabinets.KINDS)


@bp.route("/admin/cabinets/<int:cid>/delete", methods=["POST"])
@permission_required("cabinets.manage")
def delete(cid):
    action, msg = deletion.delete_cabinet(get_db(), cid)
    if action == "missing":
        abort(404)
    flash(msg)
    return redirect("/admin/cabinets")


@bp.route("/admin/cabinets/qr-sheet")
@permission_required("cabinets.manage")
def qr_sheet():
    import qrcode
    import qrcode.image.svg
    from .. import appsettings
    import os
    db = get_db()
    period = cabinets.period_of(date.today())
    configured = appsettings.get(db, "public_url") or os.environ.get("ENVSTORE_URL", "").rstrip("/")
    base = configured or ((request.host_url or "/").rstrip("/") + (current_app.config.get("URL_PREFIX") or ""))
    out = []
    for cab in db.execute("SELECT * FROM cabinets WHERE active=1 ORDER BY code"):
        url = f"{base}/inspect/{cab['code']}?t={cabinets.current_token(db, current_app.config['SECRET_KEY'], cab)}"
        buf = io.BytesIO()
        qrcode.make(url, image_factory=qrcode.image.svg.SvgPathImage, box_size=10).save(buf)
        out.append({"cab": cab, "svg": buf.getvalue().decode("utf-8").split("?>", 1)[-1]})
    return render_template("cabinet_qr_sheet.html", rows=out, period=period, permanent=cabinets.qr_permanent(db))


@bp.route("/admin/cabinets/<int:cid>/rotate", methods=["POST"])
@permission_required("cabinets.manage")
def rotate(cid):
    db = get_db()
    if db.execute("UPDATE cabinets SET qr_epoch = qr_epoch + 1 WHERE id=?", (cid,)).rowcount == 0:
        abort(404)
    flash("เปลี่ยนรหัสตู้แล้ว — QR เดิมใช้ไม่ได้ทันที กรุณาพิมพ์ QR ใหม่ติดที่ตู้")
    return redirect(f"/admin/cabinets/{cid}")


@bp.route("/admin/cabinets/forms-qr-sheet")
@permission_required("cabinets.manage")
def forms_qr_sheet():
    import qrcode
    import qrcode.image.svg
    from urllib.parse import quote
    db = get_db()
    tpl = appsettings.get(db, "forms_prefill_url")
    if not tpl:
        flash("ยังไม่ได้ตั้งลิงก์ Microsoft Forms ที่เติมค่าล่วงหน้า (ตั้งที่ ตั้งค่าระบบ)")
        return redirect("/admin/settings")
    period = cabinets.period_of(date.today())
    sand_tpl = appsettings.get(db, "forms_sand_prefill_url")
    out, skipped = [], []
    for cab in db.execute("SELECT * FROM cabinets WHERE active=1 ORDER BY code"):
        if cab["kind"] == "sandbin":                              # ถังทรายใช้ฟอร์มแยก (มีเฉพาะกระสอบทราย)
            if not sand_tpl:
                skipped.append(cab["code"])
                continue
            use = sand_tpl
        else:
            use = tpl
        token = cabinets.current_token(db, current_app.config["SECRET_KEY"], cab)
        url = use.replace("{CAB}", quote(cab["code"], safe="")).replace("{TOKEN}", quote(token, safe=""))
        buf = io.BytesIO()
        qrcode.make(url, image_factory=qrcode.image.svg.SvgPathImage, box_size=10).save(buf)
        out.append({"cab": cab, "svg": buf.getvalue().decode("utf-8").split("?>", 1)[-1], "url": url})
    if skipped:
        flash("ข้ามถังทราย " + ", ".join(skipped) + " — ยังไม่ได้ตั้งลิงก์ฟอร์มตรวจถังทราย (ตั้งที่ ตั้งค่าระบบ)")
    return render_template("cabinet_qr_sheet.html", rows=out, period=period, forms=True, permanent=cabinets.qr_permanent(db))


@bp.route("/admin/cabinets/<int:cid>/qr")
@permission_required("cabinets.manage")
def qr(cid):
    import qrcode
    import qrcode.image.svg
    db = get_db()
    cab = db.execute("SELECT * FROM cabinets WHERE id=?", (cid,)).fetchone()
    if cab is None:
        abort(404)
    period = cabinets.period_of(date.today())
    token = cabinets.current_token(db, current_app.config["SECRET_KEY"], cab)
    from .. import appsettings
    import os
    configured = appsettings.get(db, "public_url") or os.environ.get("ENVSTORE_URL", "").rstrip("/")
    base = configured or ((request.host_url or "/").rstrip("/") + (current_app.config.get("URL_PREFIX") or ""))
    url = f"{base}/inspect/{cab['code']}?t={token}"
    buf = io.BytesIO()
    qrcode.make(url, image_factory=qrcode.image.svg.SvgPathImage, box_size=10).save(buf)
    return render_template("cabinet_qr.html", cab=cab, period=period, permanent=cabinets.qr_permanent(db), url=url, svg=buf.getvalue().decode("utf-8").split("?>", 1)[-1])
