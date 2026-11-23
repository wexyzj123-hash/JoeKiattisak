"""hub/schema.py — ตารางของ Hub (รันซ้ำได้ ไม่ทำลายข้อมูลเดิม)"""
from __future__ import annotations

DDL = """
CREATE TABLE IF NOT EXISTS users (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    username      TEXT NOT NULL UNIQUE,
    name_th       TEXT NOT NULL DEFAULT '',
    password_hash TEXT NOT NULL,
    role          TEXT NOT NULL DEFAULT 'viewer'
                  CHECK (role IN ('admin','supervisor','technician','viewer')),
    active        INTEGER NOT NULL DEFAULT 1,
    pending       INTEGER NOT NULL DEFAULT 0,
    req_factory   TEXT NOT NULL DEFAULT '',
    req_department TEXT NOT NULL DEFAULT '',
    req_line      TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS settings (
    key   TEXT PRIMARY KEY,
    value TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS app_registry (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    key           TEXT NOT NULL UNIQUE,
    name_th       TEXT NOT NULL,
    url           TEXT NOT NULL,
    icon          TEXT NOT NULL DEFAULT 'app',
    enabled       INTEGER NOT NULL DEFAULT 1,
    required_role TEXT NOT NULL DEFAULT '',
    sort          INTEGER NOT NULL DEFAULT 0
);
"""


def ensure_schema(con) -> None:
    con.executescript(DDL)
    if "pending" not in {r[1] for r in con.execute("PRAGMA table_info(users)")}:
        con.execute("ALTER TABLE users ADD COLUMN pending INTEGER NOT NULL DEFAULT 0")      # 1 = สมัครเองและรอผู้ดูแลอนุมัติ
    for col in ("req_factory", "req_department", "req_line"):                              # โรงงาน/แผนก/ไลน์ที่ผู้ขอบัญชีระบุเอง (ข้อมูลอ้างอิงให้ผู้อนุมัติ)
        if col not in {r[1] for r in con.execute("PRAGMA table_info(users)")}:
            con.execute(f"ALTER TABLE users ADD COLUMN {col} TEXT NOT NULL DEFAULT ''")
    if "link_mode" not in {r[1] for r in con.execute("PRAGMA table_info(app_registry)")}:
        # sso = ส่งผู้ใช้ไป <url>/sso พร้อม token (ระบบที่รองรับ SSO) | link = เปิดที่อยู่ตรง ๆ (ระบบเดิมที่ไม่มี SSO เช่น UT CMMS / E-Checksheet) ไม่ส่ง token
        con.execute("ALTER TABLE app_registry ADD COLUMN link_mode TEXT NOT NULL DEFAULT 'sso'")
    # Safety มีบัญชีผู้ใช้ของตัวเอง: ปุ่ม Safety บน Hub เป็นลิงก์ตรง (ไม่ส่ง token) — ย้ายครั้งเดียวสำหรับแถวตั้งต้นเดิมที่ยังเป็นโหมด sso
    if con.execute("SELECT 1 FROM settings WHERE key='safety_link_mode_migrated'").fetchone() is None:
        con.execute("UPDATE app_registry SET link_mode='direct' WHERE key='safety' AND link_mode='sso'")
        con.execute("INSERT INTO settings(key, value) VALUES('safety_link_mode_migrated', '1')")
    # ชื่อตั้งต้นเดิมเป็นภาษาไทย → เปลี่ยนเป็นภาษาอังกฤษ (เฉพาะแถวที่ยังเป็นชื่อตั้งต้นเดิม ไม่แตะที่แอดมินตั้งเอง)
    for key, old, new in (("safety", "ความปลอดภัย (Safety)", "Safety"), ("utcmms", "UT CMMS (ระบบซ่อมบำรุง)", "UT CMMS")):
        con.execute("UPDATE app_registry SET name_th=? WHERE key=? AND name_th=?", (new, key, old))
    con.commit()


LINK_MODES = ("sso", "link", "direct")
LINK_SEEDS = (("UTCMMS_URL", "utcmms", "UT CMMS", 20), ("ECHECK_URL", "echeck", "E-Checksheet", 30), ("ENVSTORE_URL", "envstore", "Environment Store", 40))


def _alive(port: int) -> bool:
    import socket
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=0.5):
            return True
    except OSError:
        return False


# ระบบเดิมบนเครื่องเดียวกัน (พอร์ต 5000): ถ้าไม่ได้ตั้ง URL ไว้และพบว่ามีโปรแกรมฟังอยู่ที่ 5000 จะเพิ่มปุ่มให้เอง (ใช้ localhost แล้วระบบสลับเป็นที่อยู่ที่ผู้ใช้เปิดเข้ามา)
LEGACY_DEFAULTS = {"utcmms": "http://localhost:5000/", "echeck": "http://localhost:5000/echeck/dashboard"}


def seed_link_apps(con, env, hub_port: int | None = None, probe=_alive) -> None:
    """ใส่ปุ่มเชื่อมไประบบเดิมจาก .env (UTCMMS_URL, ECHECK_URL) หรือค้นหาเองที่พอร์ต 5000 — ไม่ทับ/ไม่เปิดกลับค่าที่แอดมินแก้ใน Hub แล้ว; รับเฉพาะ http(s)"""
    try:
        port = int(hub_port if hub_port is not None else (env.get("HUB_PORT") or 5000))
    except ValueError:
        port = 5000
    auto = port != 5000 and probe(5000)
    for var, key, name, sort in LINK_SEEDS:
        url = (env.get(var) or "").strip()
        if not url and auto and key in LEGACY_DEFAULTS:
            url = LEGACY_DEFAULTS[key]
        if not url and key == "envstore":                      # Environment Store: ตรวจพบว่ารันอยู่ที่ ENV_PORT (ค่าเริ่ม 5300) → ใส่ปุ่มให้เอง
            try:
                eport = int(env.get("ENV_PORT") or 5300)
            except ValueError:
                eport = 5300
            if probe(eport):
                url = f"http://localhost:{eport}/"
        if url.lower().startswith(("http://", "https://")) and " " not in url:
            con.execute("INSERT OR IGNORE INTO app_registry(key,name_th,url,icon,sort,link_mode) VALUES(?,?,?,?,?,'link')", (key, name, url, "layers", sort))
    con.commit()


def seed_default_apps(con, safety_url: str) -> None:
    """ใส่ระบบ Safety เป็นรายการแรกถ้ายังไม่มี (ไม่ทับค่าที่แอดมินแก้แล้ว)"""
    con.execute("INSERT OR IGNORE INTO app_registry(key,name_th,url,icon,sort,link_mode) VALUES('safety',?,?,'shield',10,'direct')",
                ("Safety", safety_url))
    con.commit()
