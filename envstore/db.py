"""envstore/db.py — SQLite (1 connection ต่อ request) แนวเดียวกับ safety/db.py"""
from __future__ import annotations

import os
import sqlite3

from flask import current_app, g


def connect(path: str) -> sqlite3.Connection:
    con = sqlite3.connect(path, timeout=15, isolation_level=None)       # จัดการ transaction เอง (BEGIN IMMEDIATE ในฟังก์ชันที่ต้องล็อก)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA journal_mode=WAL")
    con.execute("PRAGMA busy_timeout=15000")
    con.execute("PRAGMA synchronous=NORMAL")
    con.execute("PRAGMA foreign_keys=ON")
    return con


def get_db() -> sqlite3.Connection:
    if "db" not in g:
        g.db = connect(current_app.config["DATABASE"])
    return g.db


def close_db(_exc=None) -> None:
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_app(app) -> None:
    from .schema import ensure_schema
    os.makedirs(os.path.dirname(os.path.abspath(app.config["DATABASE"])), exist_ok=True)
    con = connect(app.config["DATABASE"])
    try:
        ensure_schema(con)
    finally:
        con.close()
    app.teardown_appcontext(close_db)
