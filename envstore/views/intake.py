"""envstore/views/intake.py — ตารางพักผลตรวจจาก Forms, ทะเบียนผู้มีสิทธิ์ตรวจ, ตั้งค่า Microsoft 365"""
from __future__ import annotations

import csv
import io

from flask import Blueprint, Response, abort, current_app, flash, g, redirect, render_template, request

from .. import appsettings, deletion, flowgen, inspections, inspectors, intake, items, m365cfg
from ..db import get_db
from ..ledger import ascii_int
from ..security import permission_required

bp = Blueprint("intake", __name__)


def _secret() -> str:
    return current_app.config["SECRET_KEY"]


@bp.route("/intake")
@permission_required("intake.manage")
def index():
    db = get_db()
    status = request.args.get("status", "needs_review")
    if status not in ("needs_review", "accepted", "rejected", "pending", "all"):
        status = "needs_review"
    q = "SELECT * FROM intake_rows" + ("" if status == "all" else " WHERE status=?") + " ORDER BY id DESC LIMIT 200"
    rows = db.execute(q, () if status == "all" else (status,)).fetchall()
    counts = {r[0]: r[1] for r in db.execute("SELECT status, COUNT(*) FROM intake_rows GROUP BY status")}
    runs = db.execute("SELECT * FROM intake_runs ORDER BY id DESC LIMIT 8").fetchall()
    audits = db.execute("SELECT s.id, s.period, s.submitted_at, s.employee_id, s.inspector_name, c.code FROM inspections s JOIN cabinets c ON c.id=s.cabinet_id "
                        "WHERE s.audit_flag=1 AND s.status<>'superseded' ORDER BY s.id DESC LIMIT 50").fetchall()
    cfg = m365cfg.view(db, _secret())
    stale = bool(cfg["configured"] and cfg["enabled"] and not db.execute(
        "SELECT 1 FROM intake_runs WHERE source='graph' AND status='ok' AND finished_at > datetime('now','localtime','-6 hours')").fetchone())
    return render_template("intake.html", rows=rows, status=status, counts=counts, runs=runs, audits=audits, cfg=cfg, stale=stale)


@bp.route("/intake/pull", methods=["POST"])
@permission_required("intake.manage")
def pull_now():
    db = get_db()
    cfg = m365cfg.get(db, _secret())
    if not m365cfg.configured(cfg):
        flash("ยังไม่ได้ตั้งค่าการเชื่อม Microsoft 365 (ผู้ดูแลระบบตั้งที่ เชื่อม Microsoft 365)")
        return redirect("/intake")
    res = intake.pull(db, m365cfg.build_client(db, _secret()), _secret())
    flash(f"ดึงแล้ว: อ่าน {res['fetched']} · ใหม่ {res['new']} · ยอมรับอัตโนมัติ {res['accepted']} · ค้างตัดสิน {res['review']}" if res["status"] == "ok" else f"ดึงไม่สำเร็จ ({res['error']}) — ดูรายละเอียดในประวัติการดึง")
    return redirect("/intake")


@bp.route("/intake/upload", methods=["POST"])
@permission_required("intake.manage")
def upload():
    f = request.files.get("file")
    if f is None or not f.filename:
        flash("กรุณาเลือกไฟล์")
        return redirect("/intake")
    data = f.stream.read(intake.MAX_FILE + 1)
    out, errors = intake.import_file(get_db(), f.filename, data, _secret())
    for e in errors:
        flash(e)
    if not errors:
        flash(f"นำเข้าแล้ว: อ่าน {out['read']} · ใหม่ {out['new']} · ยอมรับอัตโนมัติ {out['accepted']} · ค้างตัดสิน {out['review']}")
    return redirect("/intake")


@bp.route("/intake/<int:rid>/<action>", methods=["POST"])
@permission_required("intake.manage")
def decide(rid, action):
    db = get_db()
    if action == "accept":
        errors = intake.decide_accept(db, rid, g.user, request.form.get("reason", ""), _secret())
    elif action == "reject":
        errors = intake.decide_reject(db, rid, g.user, request.form.get("reason", ""))
    else:
        abort(404)
    for e in errors:
        flash(e)
    if not errors:
        flash("บันทึกการตัดสินแล้ว")
    return redirect("/intake")


@bp.route("/intake/<int:rid>")
@permission_required("intake.manage")
def row_detail(rid):
    row = get_db().execute("SELECT * FROM intake_rows WHERE id=?", (rid,)).fetchone()
    if row is None:
        abort(404)
    return render_template("intake_row.html", row=row, payload=row["payload"][:5000])


@bp.route("/inspections/<int:iid>/audit", methods=["POST"])
@permission_required("intake.manage")
def audit(iid):
    errors = inspections.audit_done(get_db(), iid, g.user, request.form.get("result", ""))
    for e in errors:
        flash(e)
    if not errors:
        flash("บันทึกผลสุ่มตรวจหน้างานแล้ว")
    return redirect("/intake")


@bp.route("/intake/sharepoint-columns.csv")
@permission_required("intake.manage")
def sharepoint_columns():
    rows = [[r["column"], r["sp_type"], r["question"]] for r in flowgen.mapping(get_db())]
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["SharePoint column (internal name)", "Type", "Forms question"])
    w.writerows(rows)
    return Response("\ufeff" + buf.getvalue(), mimetype="text/csv; charset=utf-8", headers={"Content-Disposition": 'attachment; filename="sharepoint-columns.csv"'})


@bp.route("/intake/powerautomate-mapping.csv")
@permission_required("intake.manage")
def powerautomate_mapping():
    buf = io.StringIO()
    csv.writer(buf).writerows(flowgen.mapping_csv_rows(get_db()))
    return Response("\ufeff" + buf.getvalue(), mimetype="text/csv; charset=utf-8", headers={"Content-Disposition": 'attachment; filename="powerautomate-mapping.csv"'})


@bp.route("/intake/sharepoint-list-template.csv")
@permission_required("intake.manage")
def sharepoint_list_template():
    return Response("\ufeff" + flowgen.list_template_csv(get_db()), mimetype="text/csv; charset=utf-8",
                    headers={"Content-Disposition": 'attachment; filename="sharepoint-list-template.csv"'})


@bp.route("/intake/powerautomate-flow.json")
@permission_required("intake.manage")
def powerautomate_flow():
    return Response(flowgen.definition_json(get_db()), mimetype="application/json", headers={"Content-Disposition": 'attachment; filename="envstore-forms-to-sharepoint.flow.json"'})


# ---------- ทะเบียนผู้มีสิทธิ์ตรวจ ----------
@bp.route("/admin/inspectors")
@permission_required("intake.manage")
def inspectors_index():
    return render_template("inspectors.html", rows=get_db().execute("SELECT * FROM inspectors ORDER BY employee_id").fetchall())


@bp.route("/admin/inspectors", methods=["POST"])
@permission_required("intake.manage")
def inspectors_save():
    db, f = get_db(), request.form
    err = inspectors.upsert(db, f.get("employee_id"), f.get("name"), f.get("unit"), 1 if f.get("active", "1") == "1" else 0, email=f.get("email", ""))
    flash(err or "บันทึกแล้ว")
    return redirect("/admin/inspectors")


@bp.route("/admin/inspectors/<int:row_id>/delete", methods=["POST"])
@permission_required("users.manage")
def inspectors_delete(row_id):
    action, msg = deletion.delete_inspector(get_db(), row_id)
    if action == "missing":
        abort(404)
    flash(msg)
    return redirect("/admin/inspectors")


@bp.route("/admin/inspectors/choices.txt")
@permission_required("intake.manage")
def inspector_choices():
    """รายการตัวเลือกสำหรับคำถาม «ผู้ตรวจ» ใน Microsoft Forms (วางทีละบรรทัดผ่านปุ่ม Bulk add options) — ผู้ตรวจเลือกชื่อ ไม่ต้องพิมพ์รหัส/ชื่อ"""
    rows = get_db().execute("SELECT employee_id, name FROM inspectors WHERE active=1 ORDER BY employee_id").fetchall()
    return Response("\n".join(f"{r['employee_id']} — {r['name']}" for r in rows) + "\n", mimetype="text/plain; charset=utf-8",
                    headers={"Content-Disposition": 'attachment; filename="forms-inspector-choices.txt"'})


@bp.route("/admin/inspectors/import", methods=["POST"])
@permission_required("intake.manage")
def inspectors_import():
    f = request.files.get("file")
    if f is None or not f.filename:
        flash("กรุณาเลือกไฟล์ CSV")
        return redirect("/admin/inspectors")
    n, errors = inspectors.import_csv(get_db(), f.stream.read(1_000_001))
    for e in errors:
        flash(e)
    if not errors:
        flash(f"นำเข้า {n} รายการแล้ว")
    return redirect("/admin/inspectors")


@bp.route("/admin/inspectors/<int:iid>/toggle", methods=["POST"])
@permission_required("intake.manage")
def inspectors_toggle(iid):
    get_db().execute("UPDATE inspectors SET active = 1 - active WHERE id=?", (iid,))
    return redirect("/admin/inspectors")


# ---------- ตั้งค่า Microsoft 365 ----------
@bp.route("/admin/m365", methods=["GET", "POST"])
@permission_required("m365.manage")
def m365():
    db = get_db()
    if request.method == "POST":
        errors = m365cfg.save(db, request.form, _secret())
        for e in errors:
            flash(e)
        if not errors:
            flash("บันทึกแล้ว (ความลับไม่แสดงกลับ)")
        return redirect("/admin/m365")
    return render_template("m365.html", c=m365cfg.view(db, _secret()))


@bp.route("/admin/m365/test", methods=["POST"])
@permission_required("m365.manage")
def m365_test():
    db = get_db()
    cfg = m365cfg.get(db, _secret())
    if not m365cfg.configured(cfg):
        flash("ยังกรอกค่าไม่ครบ")
        return redirect("/admin/m365")
    from ..msgraph import GraphError
    try:
        m365cfg.build_client(db, _secret()).token(force=True)
        flash("ขอ token จาก Microsoft สำเร็จ — Tenant/Client ID/Secret ถูกต้อง (ยังไม่ได้ทดสอบสิทธิ์อ่านไซต์: กด «ดึงทันที» ที่หน้า ตารางพัก)")
    except GraphError as exc:
        flash(f"ขอ token ไม่สำเร็จ ({exc.kind} {exc.status}) — ตรวจ Tenant/Client ID/Secret และไฟร์วอลล์ขาออก")
    return redirect("/admin/m365")
