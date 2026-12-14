from datetime import date

import pytest

from envstore import cabinets
from envstore.db import connect
from tests.envstore.conftest import csrf
from tests.envstore.helpers import login, sql


@pytest.fixture
def db(app):
    con = connect(app.config["DATABASE"])
    yield con
    con.close()


def test_create_copies_default_standard(db):
    cid, errs = cabinets.create(db, "1-C2", "บำบัดน้ำเสีย", "โรงงาน 1", "สิ่งแวดล้อม")
    assert errs == [] and len(cabinets.standard(db, cid)) == 8
    std = {r["name_th"].split(" ")[0]: r["required_qty"] for r in cabinets.standard(db, cid)}
    assert std["ผ้าถู"] == 50 and std["ถุงมือยาง"] == 4


def test_copy_from_copies_another_cabinets_standard(db):
    a, _ = cabinets.create(db, "A-1", "ก", "", "u")
    cabinets.save_standard(db, a, {db.execute("SELECT id FROM items WHERE name_th LIKE 'กระสอบ%'").fetchone()[0]: "300"})
    b, errs = cabinets.create(db, "A-2", "ข", "", "u", copy_from=a)
    assert errs == [] and [(r["name_th"].split(" ")[0], r["required_qty"]) for r in cabinets.standard(db, b)] == [("กระสอบทราย", 300)]


def test_duplicate_code_and_bad_code_rejected(db):
    cabinets.create(db, "1-C2", "x", "", "u")
    assert cabinets.create(db, "1-c2", "y", "", "u")[1] and cabinets.create(db, "a b", "y", "", "u")[1] and cabinets.create(db, "ok", " ", "", "u")[1]


def test_token_valid_current_and_previous_month_only():
    t_now = cabinets.qr_token("s", "1-C2", "2026-11")
    assert cabinets.token_ok("s", "1-C2", t_now, date(2026, 11, 19))
    assert cabinets.token_ok("s", "1-C2", t_now, date(2026, 12, 3))
    assert not cabinets.token_ok("s", "1-C2", t_now, date(2027, 1, 3))
    assert not cabinets.token_ok("s", "1-C3", t_now, date(2026, 11, 19)) and not cabinets.token_ok("s", "1-C2", "", date(2026, 11, 19))
    assert cabinets.token_ok("s", "1-C2", cabinets.qr_token("s", "1-C2", "2026-12"), date(2027, 1, 5))


@pytest.mark.parametrize("bad", ["-1", "1.5", "x", "²", "1000001"])
def test_required_qty_validation(db, bad):
    cid, _ = cabinets.create(db, "Z-1", "z", "", "u")
    iid = db.execute("SELECT id FROM items LIMIT 1").fetchone()[0]
    before = len(cabinets.standard(db, cid))
    assert cabinets.save_standard(db, cid, {iid: bad}) and len(cabinets.standard(db, cid)) == before


def test_qr_page_admin_only_and_contains_svg(app, db):
    cid, _ = cabinets.create(db, "1-C2", "x", "", "u")
    assert login(app, "viewer").get(f"/admin/cabinets/{cid}/qr").status_code == 403
    html = login(app, "admin").get(f"/admin/cabinets/{cid}/qr").get_data(as_text=True)
    assert "<svg" in html and "/inspect/1-C2?t=" in html


def test_admin_cabinet_pages_and_unit_on_users(app):
    c = login(app, "admin")
    c.post("/admin/cabinets", data={"_csrf": csrf(c), "code": "9-C1", "name_th": "ทดสอบ", "plant": "P", "unit": "ผลิต 1"})
    assert sql(app, "SELECT unit FROM cabinets WHERE code='9-C1'")[0]["unit"] == "ผลิต 1"
    c.post("/admin/users", data={"_csrf": csrf(c), "username": "sv01", "name": "หัวหน้า", "password": "password123", "role": "supervisor", "unit": "ผลิต 1"})
    assert sql(app, "SELECT unit FROM users WHERE username='sv01'")[0]["unit"] == "ผลิต 1"
