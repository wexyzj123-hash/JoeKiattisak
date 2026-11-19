from envstore.accounts import create_user
from envstore.db import connect


def login(app, role="admin", username=None):
    con = connect(app.config["DATABASE"])
    try:
        uid = create_user(con, username=username or f"{role}-{con.execute('SELECT COUNT(*)+1 FROM users').fetchone()[0]}", name="ทดสอบ", password="password123", role=role)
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
