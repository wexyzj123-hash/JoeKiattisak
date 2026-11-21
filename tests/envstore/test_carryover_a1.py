import pytest

from envstore import counts, ledger, rfq
from envstore.db import connect
from tests.envstore.conftest import csrf
from tests.envstore.helpers import login, sql, stock


@pytest.fixture
def db(app):
    con = connect(app.config["DATABASE"])
    yield con
    con.close()


def _id(db, prefix):
    return db.execute("SELECT id FROM items WHERE name_th LIKE ?", (prefix + "%",)).fetchone()[0]


def test_count_rejected_when_system_qty_changed_since_page_load(db):
    i = _id(db, "พลั่ว")
    ledger.receive(db, i, 5)
    ledger.issue(db, i, 2)                                         # หลังเปิดหน้านับ มีการจ่ายออก
    cid, errs = counts.record_count(db, {i: "5"}, reasons={i: "พบเพิ่ม"}, user_id=None, count_date="2026-11-21", expected={i: 5})
    assert cid == 0 and any("เปลี่ยนไปแล้ว" in e for e in errs) and ledger.balance(db, i) == 3


def test_count_page_posts_shown_qty_and_succeeds_when_unchanged(app, db):
    i = _id(db, "พลั่ว")
    ledger.receive(db, i, 5)
    c = login(app, "storekeeper")
    r = c.post("/store/count", data={"_csrf": csrf(c), f"counted_{i}": "5", f"sys_{i}": "5"}, follow_redirects=True)
    assert "บันทึกการนับแล้ว" in r.get_data(as_text=True)


def test_rfq_remove_keeps_other_edits(app, db):
    stock(app)
    c = login(app, "storekeeper")
    c.post("/rfq/new", data={"_csrf": csrf(c)})
    rid = sql(app, "SELECT id FROM rfqs")[0]["id"]
    ls = sql(app, "SELECT id FROM rfq_lines ORDER BY id")
    a, b = ls[0]["id"], ls[1]["id"]
    c.post(f"/rfq/{rid}/lines", data={"_csrf": csrf(c), "line_id": [a, b], f"brand_{a}": "ลบทิ้ง", f"brand_{b}": "ยี่ห้อ X", f"qty_{a}": "1", f"qty_{b}": "7", f"spec_{a}": "", f"spec_{b}": "", "remove": str(a)})
    rows = sql(app, "SELECT id, brand_wanted, qty FROM rfq_lines")
    assert a not in [r["id"] for r in rows] and [(r["brand_wanted"], r["qty"]) for r in rows if r["id"] == b] == [("ยี่ห้อ X", 7)]


def test_password_reset_ends_existing_session(app):
    admin = login(app, "admin")
    victim = login(app, "viewer")
    assert victim.get("/store").status_code == 200
    admin.post(f"/admin/users/{victim.uid}", data={"_csrf": csrf(admin), "role": "viewer", "active": "1", "password": "newpassword99"})
    assert victim.get("/store").status_code == 302


def test_duplicate_user_race_is_flash_not_500(app, monkeypatch):
    from envstore import accounts
    c = login(app, "admin", username="adm1")
    monkeypatch.setattr(accounts, "validate_new", lambda *a, **k: [])          # จำลองว่าตรวจซ้ำแล้วผ่านแต่ DB ชน
    r = c.post("/admin/users", data={"_csrf": csrf(c), "username": "ADM1", "name": "x", "password": "password123", "role": "viewer"})
    assert r.status_code == 302


def test_receive_form_warns_about_open_rfq(app, db):
    stock(app)
    c = login(app, "storekeeper")
    c.post("/rfq/new", data={"_csrf": csrf(c)})
    rid = sql(app, "SELECT id FROM rfqs")[0]["id"]
    c.post(f"/rfq/{rid}/send", data={"_csrf": csrf(c), "supplier": "A"})
    html = c.get("/store/receive").get_data(as_text=True)
    assert "ใบขอราคาค้างรับ" in html and f"/rfq/{rid}" in html
