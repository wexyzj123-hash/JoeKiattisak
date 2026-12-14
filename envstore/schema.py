"""envstore/schema.py — ตารางของ Environment Store (รันซ้ำได้ ไม่ทำลายข้อมูลเดิม)"""
from __future__ import annotations

DDL = """
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT NOT NULL COLLATE NOCASE UNIQUE,
    name TEXT NOT NULL DEFAULT '',
    role TEXT NOT NULL DEFAULT 'viewer',
    active INTEGER NOT NULL DEFAULT 1,
    password_hash TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL DEFAULT (datetime('now','localtime'))
);
CREATE TABLE IF NOT EXISTS app_settings (key TEXT PRIMARY KEY, value TEXT NOT NULL DEFAULT '');
CREATE TABLE IF NOT EXISTS items (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    code TEXT NOT NULL COLLATE NOCASE UNIQUE,
    name_th TEXT NOT NULL,
    name_en TEXT NOT NULL DEFAULT '',
    unit TEXT NOT NULL,
    min_qty INTEGER,
    max_qty INTEGER NOT NULL,
    spec TEXT NOT NULL DEFAULT '',
    consumable INTEGER NOT NULL DEFAULT 1,
    active INTEGER NOT NULL DEFAULT 1,
    sort INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS movements (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    item_id INTEGER NOT NULL REFERENCES items(id),
    kind TEXT NOT NULL CHECK (kind IN ('receipt','issue','count_adjust','adjust')),
    qty INTEGER NOT NULL CHECK (qty <> 0),
    ref_type TEXT NOT NULL DEFAULT '',
    ref_id INTEGER,
    reason TEXT NOT NULL DEFAULT '',
    note TEXT NOT NULL DEFAULT '',
    user_id INTEGER REFERENCES users(id),
    created_at TEXT NOT NULL DEFAULT (datetime('now','localtime'))
);
CREATE INDEX IF NOT EXISTS ix_movements_item ON movements(item_id);
CREATE TRIGGER IF NOT EXISTS movements_no_update BEFORE UPDATE ON movements BEGIN SELECT RAISE(ABORT, 'movements are append-only'); END;
CREATE TRIGGER IF NOT EXISTS movements_no_delete BEFORE DELETE ON movements BEGIN SELECT RAISE(ABORT, 'movements are append-only'); END;
CREATE TABLE IF NOT EXISTS stock_counts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    count_date TEXT NOT NULL,
    user_id INTEGER REFERENCES users(id),
    created_at TEXT NOT NULL DEFAULT (datetime('now','localtime'))
);
CREATE TABLE IF NOT EXISTS stock_count_lines (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    count_id INTEGER NOT NULL REFERENCES stock_counts(id),
    item_id INTEGER NOT NULL REFERENCES items(id),
    system_qty INTEGER NOT NULL,
    counted_qty INTEGER NOT NULL,
    movement_id INTEGER REFERENCES movements(id)
);
CREATE TABLE IF NOT EXISTS rfqs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    number TEXT NOT NULL UNIQUE,
    status TEXT NOT NULL DEFAULT 'draft' CHECK (status IN ('draft','sent','received','closed','cancelled')),
    supplier TEXT NOT NULL DEFAULT '',
    note TEXT NOT NULL DEFAULT '',
    created_by INTEGER REFERENCES users(id),
    created_at TEXT NOT NULL DEFAULT (datetime('now','localtime')),
    sent_at TEXT,
    closed_at TEXT
);
CREATE TABLE IF NOT EXISTS rfq_lines (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    rfq_id INTEGER NOT NULL REFERENCES rfqs(id),
    item_id INTEGER NOT NULL REFERENCES items(id),
    spec TEXT NOT NULL DEFAULT '',
    brand_wanted TEXT NOT NULL DEFAULT '',
    qty INTEGER NOT NULL,
    unit TEXT NOT NULL DEFAULT '',
    reason TEXT NOT NULL DEFAULT '',
    received_qty INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS doc_counters (key TEXT PRIMARY KEY, n INTEGER NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS cabinets (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    code TEXT NOT NULL COLLATE NOCASE UNIQUE,
    name_th TEXT NOT NULL,
    plant TEXT NOT NULL DEFAULT '',
    unit TEXT NOT NULL DEFAULT '',
    active INTEGER NOT NULL DEFAULT 1
);
CREATE TABLE IF NOT EXISTS cabinet_items (
    cabinet_id INTEGER NOT NULL REFERENCES cabinets(id),
    item_id INTEGER NOT NULL REFERENCES items(id),
    required_qty INTEGER NOT NULL,
    PRIMARY KEY (cabinet_id, item_id)
);
CREATE TABLE IF NOT EXISTS inspections (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    cabinet_id INTEGER NOT NULL REFERENCES cabinets(id),
    period TEXT NOT NULL,
    inspector_id INTEGER REFERENCES users(id),
    status TEXT NOT NULL DEFAULT 'submitted' CHECK (status IN ('submitted','confirmed','superseded')),
    checks TEXT NOT NULL DEFAULT '',
    note TEXT NOT NULL DEFAULT '',
    submitted_at TEXT NOT NULL DEFAULT (datetime('now','localtime')),
    confirmed_by INTEGER REFERENCES users(id),
    confirmed_at TEXT
);
CREATE INDEX IF NOT EXISTS ix_insp_cab_period ON inspections(cabinet_id, period);
CREATE TABLE IF NOT EXISTS inspection_lines (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    inspection_id INTEGER NOT NULL REFERENCES inspections(id),
    item_id INTEGER NOT NULL REFERENCES items(id),
    required_qty INTEGER NOT NULL,
    counted_qty INTEGER NOT NULL,
    condition TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS requisitions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    number TEXT NOT NULL UNIQUE,
    cabinet_id INTEGER NOT NULL REFERENCES cabinets(id),
    inspection_id INTEGER NOT NULL UNIQUE REFERENCES inspections(id),
    status TEXT NOT NULL DEFAULT 'open' CHECK (status IN ('open','issued','confirmed','cancelled')),
    pickup_at TEXT,
    created_at TEXT NOT NULL DEFAULT (datetime('now','localtime')),
    issued_at TEXT,
    confirmed_by INTEGER REFERENCES users(id),
    confirmed_at TEXT
);
CREATE TABLE IF NOT EXISTS requisition_lines (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    requisition_id INTEGER NOT NULL REFERENCES requisitions(id),
    item_id INTEGER NOT NULL REFERENCES items(id),
    qty_needed INTEGER NOT NULL,
    qty_issued INTEGER NOT NULL DEFAULT 0,
    reason TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS inspection_events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    inspection_id INTEGER NOT NULL REFERENCES inspections(id),
    kind TEXT NOT NULL,
    user_id INTEGER REFERENCES users(id),
    reason TEXT NOT NULL DEFAULT '',
    at TEXT NOT NULL DEFAULT (datetime('now','localtime'))
);
CREATE TABLE IF NOT EXISTS outbox (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    channel TEXT NOT NULL CHECK (channel IN ('email','teams')),
    target TEXT NOT NULL DEFAULT '',
    dedupe_key TEXT NOT NULL,
    subject TEXT NOT NULL,
    body TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL DEFAULT 'pending' CHECK (status IN ('pending','sent','failed')),
    attempts INTEGER NOT NULL DEFAULT 0,
    last_error TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL DEFAULT (datetime('now','localtime')),
    sent_at TEXT,
    UNIQUE (channel, dedupe_key, target)
);
CREATE TABLE IF NOT EXISTS inspectors (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    employee_id TEXT NOT NULL COLLATE NOCASE UNIQUE,
    name TEXT NOT NULL,
    unit TEXT NOT NULL DEFAULT '',
    active INTEGER NOT NULL DEFAULT 1
);
CREATE TABLE IF NOT EXISTS intake_rows (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    external_id TEXT NOT NULL UNIQUE,
    source TEXT NOT NULL CHECK (source IN ('graph','excel')),
    payload TEXT NOT NULL,
    received_at TEXT NOT NULL DEFAULT (datetime('now','localtime')),
    submitted_at TEXT,
    employee_id TEXT NOT NULL DEFAULT '',
    cabinet_code TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL DEFAULT 'pending' CHECK (status IN ('pending','accepted','needs_review','rejected')),
    reason TEXT NOT NULL DEFAULT '',
    inspection_id INTEGER REFERENCES inspections(id),
    decided_by INTEGER REFERENCES users(id),
    decided_at TEXT
);
CREATE INDEX IF NOT EXISTS ix_intake_status ON intake_rows(status);
CREATE TABLE IF NOT EXISTS intake_runs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    source TEXT NOT NULL,
    started_at TEXT NOT NULL DEFAULT (datetime('now','localtime')),
    finished_at TEXT,
    status TEXT NOT NULL DEFAULT 'running',
    fetched INTEGER NOT NULL DEFAULT 0,
    new_rows INTEGER NOT NULL DEFAULT 0,
    accepted INTEGER NOT NULL DEFAULT 0,
    review INTEGER NOT NULL DEFAULT 0,
    error TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS notifications (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL REFERENCES users(id),
    title TEXT NOT NULL,
    link TEXT NOT NULL DEFAULT '',
    dedupe_key TEXT NOT NULL UNIQUE,
    created_at TEXT NOT NULL DEFAULT (datetime('now','localtime')),
    read_at TEXT
);
"""


def ensure_schema(con) -> None:
    con.executescript(DDL)
    cols = {r[1] for r in con.execute("PRAGMA table_info(users)")}
    if "unit" not in cols:
        con.execute("ALTER TABLE users ADD COLUMN unit TEXT NOT NULL DEFAULT ''")
    if "requisitions" in {r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'")} and "issued_by" not in {r[1] for r in con.execute("PRAGMA table_info(requisitions)")}:
        con.execute("ALTER TABLE requisitions ADD COLUMN issued_by INTEGER REFERENCES users(id)")
    if "email" not in cols:
        con.execute("ALTER TABLE users ADD COLUMN email TEXT NOT NULL DEFAULT ''")
    rcols = {r[1] for r in con.execute("PRAGMA table_info(requisitions)")}
    for col, ddl in (("prepared_at", "TEXT"), ("prepared_by", "INTEGER REFERENCES users(id)"), ("received_at", "TEXT"), ("received_by", "INTEGER REFERENCES users(id)"), ("received_emp", "TEXT"), ("confirmed_emp", "TEXT")):
        if col not in rcols:
            con.execute(f"ALTER TABLE requisitions ADD COLUMN {col} {ddl}")
    if "requisition_id" not in {r[1] for r in con.execute("PRAGMA table_info(intake_rows)")}:
        con.execute("ALTER TABLE intake_rows ADD COLUMN requisition_id INTEGER REFERENCES requisitions(id)")
    if "email" not in {r[1] for r in con.execute("PRAGMA table_info(inspectors)")}:
        con.execute("ALTER TABLE inspectors ADD COLUMN email TEXT NOT NULL DEFAULT ''")
    if "kind" not in {r[1] for r in con.execute("PRAGMA table_info(cabinets)")}:
        con.execute("ALTER TABLE cabinets ADD COLUMN kind TEXT NOT NULL DEFAULT 'cabinet'")
    if "qr_epoch" not in {r[1] for r in con.execute("PRAGMA table_info(cabinets)")}:
        con.execute("ALTER TABLE cabinets ADD COLUMN qr_epoch INTEGER NOT NULL DEFAULT 0")
    icols = {r[1] for r in con.execute("PRAGMA table_info(inspections)")}
    for col, ddl in (("source", "TEXT NOT NULL DEFAULT 'web'"), ("employee_id", "TEXT NOT NULL DEFAULT ''"), ("inspector_name", "TEXT NOT NULL DEFAULT ''"), ("audit_flag", "INTEGER NOT NULL DEFAULT 0")):
        if col not in icols:
            con.execute(f"ALTER TABLE inspections ADD COLUMN {col} {ddl}")
    if "pw_epoch" not in cols:
        con.execute("ALTER TABLE users ADD COLUMN pw_epoch INTEGER NOT NULL DEFAULT 0")
    from . import items
    items.seed_regulation_items(con)
