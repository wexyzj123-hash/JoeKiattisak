"""envstore/views/cabdash.py — แดชบอร์ดรวมสถานะตู้ + Control List"""
from __future__ import annotations

import re
from datetime import date

from flask import Blueprint, Response, render_template, request

from .. import cabdash, cabinets
from ..db import get_db
from ..ledger import ascii_int
from ..security import permission_required

bp = Blueprint("cabdash", __name__)
XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


def _period() -> str:
    p = request.args.get("period", "")
    return p if re.fullmatch(r"20\d\d-(0[1-9]|1[0-2])", p) else cabinets.period_of(date.today())


@bp.route("/cabinets")
@permission_required("store.view")
def index():
    db = get_db()
    plant = request.args.get("plant", "")[:60]
    m = cabdash.matrix(db, _period(), plant)
    plants = [r[0] for r in db.execute("SELECT DISTINCT plant FROM cabinets WHERE plant<>'' ORDER BY plant")]
    return render_template("cabinets_dash.html", m=m, plants=plants, plant=plant, k=cabdash.kpis(db))


@bp.route("/cabinets/export.xlsx")
@permission_required("store.view")
def export():
    data = cabdash.matrix_xlsx(cabdash.matrix(get_db(), _period(), request.args.get("plant", "")[:60]))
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
