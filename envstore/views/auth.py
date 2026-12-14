"""envstore/views/auth.py — ตั้งผู้ดูแลคนแรก, เข้าสู่ระบบ, ออกจากระบบ"""
from __future__ import annotations

import sqlite3

from flask import Blueprint, abort, flash, g, redirect, render_template, request, session

from shared.auth import check_password, hash_password, safe_next
from shared.loginguard import LoginGuard

from .. import accounts
from ..db import get_db

bp = Blueprint("auth", __name__)
guard = LoginGuard()
_DUMMY: list[str] = []


def _dummy_hash() -> str:
    if not _DUMMY:
        _DUMMY.append(hash_password("dummy-password-for-timing"))
    return _DUMMY[0]


@bp.route("/setup", methods=["GET", "POST"])
def setup():
    db = get_db()
    if accounts.admin_exists(db):
        abort(404)
    if request.method == "POST":
        f = request.form
        errors = accounts.validate_new(db, f.get("username", "").strip(), f.get("name", ""), f.get("password", ""), "admin")
        if f.get("password", "") != f.get("password2", ""):
            errors.append("รหัสผ่านสองช่องไม่ตรงกัน")
        if not errors:
            try:
                uid = accounts.create_user(db, username=f["username"].strip(), name=f["name"], password=f["password"], role="admin")
            except sqlite3.IntegrityError:
                flash("ชื่อผู้ใช้นี้ถูกใช้แล้ว")
                return render_template("setup.html")
            if db.execute("SELECT COUNT(*) FROM users WHERE role='admin'").fetchone()[0] > 1:       # มีคนสร้างผู้ดูแลคนแรกพร้อมกัน
                db.execute("DELETE FROM users WHERE id=?", (uid,))
                abort(404)
            session.clear()
            session["uid"] = uid
            session["pwe"] = 0
            return redirect("/")
        for e in errors:
            flash(e)
    return render_template("setup.html")


@bp.route("/login", methods=["GET", "POST"])
def login():
    db = get_db()
    nxt = safe_next(request.values.get("next"))
    if not accounts.admin_exists(db):
        return redirect("/setup")
    if g.get("user") is not None:
        return redirect(nxt)
    if request.method == "POST":
        username, password = request.form.get("username", "").strip(), request.form.get("password", "")
        ip = request.remote_addr or "?"
        wait = guard.locked_for(ip, username)
        if wait:
            flash(f"ลองผิดหลายครั้งเกินไป กรุณารออีกประมาณ {max(1, wait // 60)} นาทีแล้วลองใหม่")
            return render_template("login.html", next=nxt), 429
        row = db.execute("SELECT * FROM users WHERE lower(username)=lower(?)", (username,)).fetchone() if username else None
        stored = row["password_hash"] if row and row["password_hash"] else _dummy_hash()
        good = check_password(stored, password) and bool(row and row["password_hash"])
        if row and good and row["active"]:
            guard.ok(ip, username)
            session.clear()
            session["uid"] = row["id"]
            session["pwe"] = row["pw_epoch"]
            session.permanent = True
            return redirect(nxt)
        if row and good:
            flash("บัญชีนี้ถูกปิดใช้งาน กรุณาติดต่อผู้ดูแลระบบ")
        else:
            guard.failed(ip, username)
            flash("ชื่อผู้ใช้หรือรหัสผ่านไม่ถูกต้อง")
    return render_template("login.html", next=nxt)


@bp.route("/logout", methods=["POST"])
def logout():
    session.clear()
    return redirect("/login")
