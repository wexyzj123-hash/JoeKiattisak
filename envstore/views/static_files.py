"""envstore/views/static_files.py — ไฟล์ธีมร่วมจาก shared/ และ CSS ของระบบนี้"""
from __future__ import annotations

import os

from flask import Blueprint, send_file

bp = Blueprint("static_files", __name__)
SHARED = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "shared")
ASSETS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets")


@bp.route("/static/theme.css")
def theme_css():
    return send_file(os.path.join(SHARED, "theme.css"), mimetype="text/css", max_age=3600)


@bp.route("/static/theme.js")
def theme_js():
    return send_file(os.path.join(SHARED, "theme.js"), mimetype="text/javascript", max_age=3600)


@bp.route("/static/envstore.css")
def envstore_css():
    return send_file(os.path.join(ASSETS, "envstore.css"), mimetype="text/css", max_age=300)
