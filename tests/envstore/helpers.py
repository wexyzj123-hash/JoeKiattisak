from envstore.accounts import create_user
from envstore.db import connect


def login(app, role="admin", username=None, unit=""):
    con = connect(app.config["DATABASE"])
    try:
        uid = create_user(con, username=username or f"{role}-{con.execute('SELECT COUNT(*)+1 FROM users').fetchone()[0]}", name="ทดสอบ", password="password123", role=role, unit=unit)
    finally:
        con.close()
    c = app.test_client()
    with c.session_transaction() as s:
        s["uid"] = uid
    c.uid = uid
    return c


def sql(app, q, args=()):
    con = connect(app.config["DATABASE"])
    try:
        return con.execute(q, args).fetchall()
    finally:
        con.close()


SCENARIO = {"พลั่ว": 2, "ผ้าถู": 85, "รองเท้าบูท": 3, "ถุงมือยาง": 2, "ถุงขยะ": 6, "โรลปลั๊กไฟ": 1, "สายยาง": 0,
            "ปั๊มสูบน้ำ": 2, "สลิงผ้าใบ": 1, "ไฟฉาย": 1, "กระสอบทราย": 340}


def stock(app, levels=None):
    """ตั้งยอดตั้งต้นของสโตร์ตาม mockup: คืน dict ชื่อ (ขึ้นต้น) → item_id"""
    from envstore import ledger
    con = connect(app.config["DATABASE"])
    ids = {}
    try:
        for prefix, qty in (levels or SCENARIO).items():
            iid = con.execute("SELECT id FROM items WHERE name_th LIKE ?", (prefix + "%",)).fetchone()[0]
            ids[prefix] = iid
            if qty:
                ledger.receive(con, iid, qty)
    finally:
        con.close()
    return ids


def make_cabinet(app, code="1-C2", unit="ผลิต 1"):
    from envstore import cabinets
    con = connect(app.config["DATABASE"])
    try:
        cid, errs = cabinets.create(con, code, "ตู้ทดสอบ", "โรงงาน 1", unit)
        assert not errs
    finally:
        con.close()
    return cid


def token(app, code="1-C2"):
    from datetime import date
    from envstore import cabinets
    return cabinets.qr_token(app.config["SECRET_KEY"], code, cabinets.period_of(date.today()))


def full_counts(app, cid, overrides=None):
    """นับครบตามมาตรฐานทุกรายการ (ชื่อขึ้นต้น → จำนวน ใช้ทับค่าบางรายการ) คืน (counts, conditions)"""
    from envstore import cabinets
    con = connect(app.config["DATABASE"])
    try:
        std = cabinets.standard(con, cid)
    finally:
        con.close()
    counts, conds = {}, {}
    for s in std:
        counts[s["item_id"]] = str(s["required_qty"])
        for k, v in (overrides or {}).items():
            if s["name_th"].startswith(k):
                counts[s["item_id"]] = str(v)
        if not s["consumable"]:
            conds[s["item_id"]] = "ok"
    return counts, conds
