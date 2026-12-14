"""envstore/app.py — ระบบตู้ฉุกเฉินและสโตร์กลาง (Environment Store) ของแผนกสิ่งแวดล้อม"""
from __future__ import annotations

import hashlib
import os
from datetime import timedelta

from flask import Flask

from . import db as envdb
from .security import install_csrf

ROOT = os.path.dirname(os.path.abspath(__file__))


def resolve_secret() -> str:
    """คีย์ลับของแอป: ENV_SECRET_KEY ถ้ามี ไม่งั้นอนุมานจาก SSO_SECRET (ติดตั้งเก่าที่ยังไม่มี ENV_SECRET_KEY) — เครื่องมือบรรทัดคำสั่งต้องใช้ฟังก์ชันนี้ ไม่อ่าน ENV_SECRET_KEY ตรงๆ"""
    key = os.environ.get("ENV_SECRET_KEY")
    sso = os.environ.get("SSO_SECRET", "")
    if key:
        return key
    if sso:
        return hashlib.sha256(("envstore-session:" + sso).encode()).hexdigest()
    raise RuntimeError("ต้องตั้ง ENV_SECRET_KEY ในไฟล์ .env (ไม่ใช้คีย์เดาได้)")


def create_app(test_config: dict | None = None) -> Flask:
    from shared.timezone import apply_timezone
    apply_timezone()
    app = Flask(__name__)
    app.config.update(
        DATABASE=os.environ.get("ENV_DATABASE", os.path.join(ROOT, "data", "envstore.db")),
        SESSION_COOKIE_NAME="aiat_envstore_session", PERMANENT_SESSION_LIFETIME=timedelta(hours=8),
        SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE="Lax",
    )
    app.config.setdefault("URL_PREFIX", os.environ.get("ENV_PREFIX", ""))
    if app.config.get("MAX_CONTENT_LENGTH") is None:                         # Flask ตั้งคีย์นี้เป็น None ไว้แล้ว
        app.config["MAX_CONTENT_LENGTH"] = 3 * 1024 * 1024                   # กันผู้ที่ยังไม่ล็อกอินส่งเนื้อหาใหญ่เกิน (ไฟล์นำเข้าไม่เกิน 2 MB)
    if test_config:
        app.config.update(test_config)
    if not app.config.get("SECRET_KEY"):
        app.config["SECRET_KEY"] = resolve_secret()
    envdb.init_app(app)
    install_csrf(app)
    from markupsafe import Markup
    from shared import brand
    from shared.icons import icon
    app.jinja_env.globals.update(icon=icon, aisin_wordmark=lambda *a, **k: Markup(brand.aisin_wordmark(*a, **k)),
                                 shield_logo=lambda *a, **k: Markup(brand.shield_logo(*a, **k)), BRAND_FOOTER=brand.FOOTER)
    from .security import load_user
    app.before_request(load_user)
    from .views import auth, cabdash as cabdash_views, intake as intake_views, settings as settings_views, cabinets as cabinets_views, home, inspections as inspections_views, items as items_views, notifications as notifications_views, requisitions as requisitions_views, rfq as rfq_views, static_files, store, users
    app.register_blueprint(static_files.bp)
    app.register_blueprint(auth.bp)
    app.register_blueprint(users.bp)
    app.register_blueprint(items_views.bp)
    app.register_blueprint(store.bp)
    app.register_blueprint(rfq_views.bp)
    app.register_blueprint(home.bp)
    app.register_blueprint(cabinets_views.bp)
    app.register_blueprint(inspections_views.bp)
    app.register_blueprint(cabdash_views.bp)
    app.register_blueprint(settings_views.bp)
    app.register_blueprint(intake_views.bp)
    app.register_blueprint(requisitions_views.bp)
    app.register_blueprint(notifications_views.bp)
    from . import fmt
    app.jinja_env.filters.update(th_date=fmt.th_date, th_datetime=fmt.th_datetime, qty=fmt.qty, st_class=fmt.st_class)

    @app.context_processor
    def _nav():
        from flask import g, request
        from .nav import nav_items
        from .perms import ROLES, ROLE_TH
        if g.get("user") is None:
            return {}
        from . import notify
        from .db import get_db
        return {"nav": nav_items(ROLES.get(g.user["role"], frozenset()), request.path), "role_name": ROLE_TH.get(g.user["role"], g.user["role"]),
                "unread_count": notify.unread_count(get_db(), g.user["id"])}
    from shared.prefix import install_prefix
    install_prefix(app, app.config.get("URL_PREFIX"))
    return app
