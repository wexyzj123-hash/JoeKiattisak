"""envstore/views/cabdash.py — แดชบอร์ดรวมสถานะตู้ + Control List"""
from __future__ import annotations

import re
from datetime import date

from flask import Blueprint, Response, abort, current_app, flash, g, redirect, render_template, request

from .. import cabdash, cabinets
from ..db import get_db
from ..ledger import ascii_int
from ..perms import can
from ..security import permission_required

bp = Blueprint("cabdash", __name__)
XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


def _next(default: str) -> str:
    n = request.form.get("next") or ""
    return n if n.startswith("/") and not n.startswith("//") and "\\" not in n and len(n) < 300 else default


def _period() -> str:
    p = request.args.get("period", "")
    return p if re.fullmatch(r"20\d\d-(0[1-9]|1[0-2])", p) else cabinets.period_of(date.today())


STATUS_FILTERS = (("", "ทุกสถานะ"), ("short", "ขาดของ"), ("overdue", "เกินกำหนดยังไม่ส่ง"), ("notyet", "ยังไม่ส่งผลตรวจ"), ("await", "รอ SV ยืนยัน"), ("ok", "ตรวจแล้วครบ"))


def _filters():
    status = request.args.get("status", "")
    kind = request.args.get("kind", "")
    return (request.args.get("plant", "")[:60], request.args.get("unit", "")[:100], status if status in dict(STATUS_FILTERS) else "", request.args.get("q", "")[:60], kind if kind in cabinets.KINDS else "")


@bp.route("/cabinets")
@permission_required("store.view")
def index():
    from .. import reminders
    from datetime import date as _d
    db = get_db()
    plant, unit, status, q, kind = _filters()
    m = cabdash.matrix(db, _period(), plant)
    shown = cabdash.filter_rows(m["rows"], unit, status, q, kind)
    plants = [r[0] for r in db.execute("SELECT DISTINCT plant FROM cabinets WHERE plant<>'' AND active=1 ORDER BY plant")]
    units = [r[0] for r in db.execute("SELECT DISTINCT unit FROM cabinets WHERE unit<>'' AND active=1 ORDER BY unit")]
    due = reminders.due_day(db)
    return render_template("cabinets_dash.html", m=m, rows=shown, sm=cabdash.summarize(m["rows"]), plants=plants, units=units, plant=plant, unit=unit, status=status, q=q, kind=kind,
                           status_filters=STATUS_FILTERS, due=due, today=_d.today(), can_remind=can(g.user, "cabinets.manage") or can(g.user, "req.manage"),
                           can_qr=can(g.user, "cabinets.manage"), filtered=bool(plant or unit or status or q or kind))


@bp.route("/cabinets/<int:cid>")
@permission_required("store.view")
def detail(cid):
    db = get_db()
    cab = db.execute("SELECT * FROM cabinets WHERE id=?", (cid,)).fetchone()
    if cab is None:
        abort(404)
    std = cabinets.standard(db, cid)
    reqs = db.execute("SELECT r.*, (SELECT group_concat(substr(i.name_th,1,instr(i.name_th||' ',' ')-1)||' '||l.qty_needed, ', ') FROM requisition_lines l JOIN items i ON i.id=l.item_id WHERE l.requisition_id=r.id) AS what "
                      "FROM requisitions r WHERE r.cabinet_id=? ORDER BY r.id DESC LIMIT 12", (cid,)).fetchall()
    from .. import requisitions as rq
    return render_template("cabinet_detail.html", cab=cab, std=std, hist=cabdash.history(db, cid), reqs=reqs, status_th=rq.STATUS_TH,
                           can_qr=can(g.user, "cabinets.manage"), can_edit=can(g.user, "cabinets.manage"), can_remind=can(g.user, "cabinets.manage") or can(g.user, "req.manage"),
                           can_inspect=can(g.user, "inspect.submit"), token=cabinets.current_token(db, current_app.config["SECRET_KEY"], cab))


@bp.route("/cabinets/<int:cid>/remind", methods=["POST"])
@permission_required("store.view")
def remind(cid):
    """ส่งการแจ้งเตือนให้ผู้ตรวจ/SV ของหน่วยงานตู้นี้ให้ส่งผลตรวจงวดปัจจุบัน (ส่งซ้ำวันเดียวกันไม่เพิ่ม)"""
    from .. import notify
    if not (can(g.user, "cabinets.manage") or can(g.user, "req.manage")):
        abort(403)
    db = get_db()
    cab = db.execute("SELECT * FROM cabinets WHERE id=? AND active=1", (cid,)).fetchone()
    if cab is None:
        abort(404)
    period = cabinets.period_of(date.today())
    if db.execute("SELECT 1 FROM inspections WHERE cabinet_id=? AND period=? AND status<>'superseded'", (cid, period)).fetchone():
        flash("ตู้นี้ส่งผลตรวจงวดนี้แล้ว ไม่ต้องแจ้งเตือน")
        return redirect(_next("/cabinets"))
    title = f"ขอให้ตรวจตู้ {cab['code']} {cab['name_th']} และส่งผลงวด {period}"
    key = f"manual-remind-{cid}-{date.today().isoformat()}"
    ids = notify.unit_users(db, cab["unit"], "supervisor", "inspector")
    n = notify.push(db, ids, title, f"/cabinets/{cid}", key)
    for r in db.execute("SELECT email FROM inspectors WHERE active=1 AND unit=? AND email<>''", (cab["unit"] or "",)):
        n += notify.email_only(db, r[0], title, f"/cabinets/{cid}", key + "|" + r[0])
    flash(f"ส่งการแจ้งเตือนแล้ว ({n} รายการ)" if n else "ไม่มีผู้รับแจ้งเตือนใหม่ (แจ้งไปแล้ววันนี้ หรือยังไม่มีผู้ตรวจ/หัวหน้าในหน่วยงานของตู้นี้)")
    return redirect(_next(f"/cabinets/{cid}"))


@bp.route("/cabinets/export.xlsx")
@permission_required("store.view")
def export():
    plant, unit, status, q, kind = _filters()
    m = cabdash.matrix(get_db(), _period(), plant)
    m = {**m, "rows": cabdash.filter_rows(m["rows"], unit, status, q, kind)}
    data = cabdash.matrix_xlsx(m)
    return Response(data, mimetype=XLSX, headers={"Content-Disposition": 'attachment; filename="cabinet-status.xlsx"'})


def _fy() -> int:
    n = ascii_int(request.args.get("fy", ""), 4)
    return n if n and 2000 <= n <= 2100 else cabdash.fiscal_year_of(date.today())


@bp.route("/control-list")
@permission_required("store.view")
def control_list():
    fy = _fy()
    return render_template("control_list.html", fy=fy, rows=cabdash.control_list(get_db(), fy), months=cabdash.MONTHS_TH)


@bp.route("/control-list.xlsx")
@permission_required("store.view")
def control_export():
    return Response(cabdash.control_xlsx(get_db(), _fy()), mimetype=XLSX, headers={"Content-Disposition": 'attachment; filename="control-list.xlsx"'})
