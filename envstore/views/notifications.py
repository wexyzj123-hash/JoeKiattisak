"""envstore/views/notifications.py — กระดิ่งแจ้งเตือนของผู้ใช้"""
from __future__ import annotations

from flask import Blueprint, g, redirect, render_template

from ..db import get_db
from ..ledger import ascii_int
from ..security import login_required

bp = Blueprint("notifications", __name__)


@bp.route("/notifications")
@login_required
def index():
    rows = get_db().execute("SELECT * FROM notifications WHERE user_id=? ORDER BY id DESC LIMIT 100", (g.user["id"],)).fetchall()
    return render_template("notifications.html", rows=rows)


@bp.route("/notifications/read", methods=["POST"])
@login_required
def read_all():
    get_db().execute("UPDATE notifications SET read_at=datetime('now','localtime') WHERE user_id=? AND read_at IS NULL", (g.user["id"],))
    return redirect("/notifications")


@bp.route("/notifications/<int:nid>/go")
@login_required
def go(nid):
    db = get_db()
    row = db.execute("SELECT * FROM notifications WHERE id=? AND user_id=?", (nid, g.user["id"])).fetchone()
    if row is None:
        return redirect("/notifications")
    db.execute("UPDATE notifications SET read_at=COALESCE(read_at, datetime('now','localtime')) WHERE id=?", (nid,))
    link = row["link"] if (row["link"] or "").startswith("/") and not row["link"].startswith("//") else "/notifications"
    return redirect(link)
