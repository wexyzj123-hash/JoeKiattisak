"""envstore/views/settings.py — ตั้งค่าระบบ (ผู้ดูแล)"""
from __future__ import annotations

from flask import Blueprint, flash, redirect, render_template, request

from .. import appsettings
from ..db import get_db
from ..security import permission_required

bp = Blueprint("settings", __name__)


@bp.route("/admin/settings", methods=["GET", "POST"])
@permission_required("settings.manage")
def index():
    db = get_db()
    if request.method == "POST":
        errors = appsettings.validate_and_save(db, request.form)
        for e in errors:
            flash(e)
        if not errors:
            flash("บันทึกแล้ว")
        return redirect("/admin/settings")
    return render_template("settings.html", s={k: appsettings.get(db, k) for k in appsettings.DEFAULTS})
