"""envstore/security.py — CSRF (แนวเดียวกับ safety/security.py)"""
from __future__ import annotations

import hmac
import secrets

from flask import abort, request, session

CSRF_KEY = "_csrf"


def csrf_token() -> str:
    if CSRF_KEY not in session:
        session[CSRF_KEY] = secrets.token_urlsafe(32)
    return session[CSRF_KEY]


def install_csrf(app) -> None:
    app.jinja_env.globals["csrf_token"] = csrf_token

    @app.before_request
    def _check_csrf():
        if request.method in ("POST", "PUT", "PATCH", "DELETE"):
            sent = request.form.get(CSRF_KEY) or request.headers.get("X-CSRF-Token") or ""
            want = session.get(CSRF_KEY) or ""
            if not want or not hmac.compare_digest(sent, want):
                abort(400)


# ---------- ผู้ใช้ที่ล็อกอิน ----------
from functools import wraps            # noqa: E402
from urllib.parse import quote         # noqa: E402

from flask import g, redirect          # noqa: E402


def load_user() -> None:
    from .db import get_db
    g.user = None
    uid = session.get("uid")
    if uid is None:
        return
    row = get_db().execute("SELECT * FROM users WHERE id=?", (uid,)).fetchone()
    if row is None or not row["active"] or session.get("pwe", 0) != row["pw_epoch"]:      # ถูกปิดใช้งาน/เปลี่ยนรหัสผ่านโดยผู้ดูแล = session เดิมหลุด
        session.pop("uid", None)
        return
    g.user = row


def login_redirect():
    nxt = request.full_path.rstrip("?") if request.method == "GET" and request.path != "/" else ""
    return redirect("/login" + (f"?next={quote(nxt, safe='/')}" if nxt else ""))


def login_required(view):
    @wraps(view)
    def wrapped(*a, **kw):
        if g.get("user") is None:
            return login_redirect()
        return view(*a, **kw)
    return wrapped


def permission_required(perm: str):
    def deco(view):
        @wraps(view)
        @login_required
        def wrapped(*a, **kw):
            from .perms import can
            if not can(g.user, perm):
                abort(403)
            return view(*a, **kw)
        return wrapped
    return deco
