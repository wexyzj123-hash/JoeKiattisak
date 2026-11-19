"""envstore/views/home.py — หน้าแรก (แดชบอร์ด)"""
from __future__ import annotations

from flask import Blueprint, g, render_template

from .. import cabdash, dash
from ..db import get_db
from ..perms import can
from ..security import login_required

bp = Blueprint("home", __name__)


@bp.route("/")
@login_required
def index():
    return render_template("home.html", s=dash.summary(get_db()), k=cabdash.kpis(get_db()), can_rfq=can(g.user, "rfq.manage"))
