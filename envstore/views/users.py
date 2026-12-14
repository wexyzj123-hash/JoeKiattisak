"""envstore/views/users.py — ผู้ดูแลระบบจัดการบัญชีผู้ใช้"""
from __future__ import annotations

import sqlite3

from flask import Blueprint, abort, flash, g, redirect, render_template, request

from shared.auth import MIN_PASSWORD, hash_password

from .. import accounts
from ..db import get_db
from ..perms import ROLE_TH, ROLES
from ..security import permission_required

bp = Blueprint("users", __name__)


@bp.route("/admin/users")
@permission_required("users.manage")
def index():
    rows = get_db().execute("SELECT * FROM users ORDER BY id").fetchall()
    return render_template("users.html", users=rows, roles=ROLE_TH)


@bp.route("/admin/users", methods=["POST"])
@permission_required("users.manage")
def create():
    db, f = get_db(), request.form
    errors = accounts.validate_new(db, f.get("username", "").strip(), f.get("name", ""), f.get("password", ""), f.get("role", ""))
    if not accounts.valid_email(f.get("email", "")):
        errors.append("รูปแบบอีเมลไม่ถูกต้อง")
    if errors:
        for e in errors:
            flash(e)
    else:
        try:
            accounts.create_user(db, username=f["username"].strip(), name=f["name"], password=f["password"], role=f["role"], unit=f.get("unit", ""), email=f.get("email", ""))
            flash("เพิ่มผู้ใช้แล้ว")
        except sqlite3.IntegrityError:
            flash("ชื่อผู้ใช้นี้ถูกใช้แล้ว")
    return redirect("/admin/users")


@bp.route("/admin/users/<int:uid>", methods=["POST"])
@permission_required("users.manage")
def update(uid):
    db, f = get_db(), request.form
    row = db.execute("SELECT * FROM users WHERE id=?", (uid,)).fetchone()
    if row is None:
        abort(404)
    role = f.get("role", row["role"])
    active = 1 if f.get("active") else 0
    if role not in ROLES:
        flash("ประเภทผู้ใช้ไม่ถูกต้อง")
        return redirect("/admin/users")
    other_admins = db.execute("SELECT COUNT(*) FROM users WHERE role='admin' AND active=1 AND password_hash<>'' AND id<>?", (uid,)).fetchone()[0]
    if other_admins == 0 and (role != "admin" or not active):
        flash("ต้องมีผู้ดูแลระบบที่ใช้งานอยู่อย่างน้อย 1 คน")
        return redirect("/admin/users")
    pw = f.get("password", "")
    if pw and len(pw) < MIN_PASSWORD:
        flash(f"รหัสผ่านต้องยาวอย่างน้อย {MIN_PASSWORD} ตัวอักษร")
        return redirect("/admin/users")
    from ..ledger import txn
    email = (f["email"] if "email" in f else row["email"]).strip()
    if not accounts.valid_email(email):
        flash("รูปแบบอีเมลไม่ถูกต้อง")
        return redirect("/admin/users")
    with txn(db):
        db.execute("UPDATE users SET role=?, active=?, unit=?, email=? WHERE id=?", (role, active, (f["unit"] if "unit" in f else row["unit"]).strip()[:100], email[:200], uid))
        if pw:
            db.execute("UPDATE users SET password_hash=?, pw_epoch=pw_epoch+1 WHERE id=?", (hash_password(pw), uid))
    flash("บันทึกแล้ว")
    return redirect("/admin/users")
