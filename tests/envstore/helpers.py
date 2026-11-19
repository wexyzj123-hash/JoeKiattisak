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
