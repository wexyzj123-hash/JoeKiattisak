from datetime import date

import pytest

from envstore import inspections, notify, reminders, requisitions
from envstore.db import connect
from tests.envstore.conftest import csrf
from tests.envstore.helpers import full_counts, login, make_cabinet, sql, stock


@pytest.fixture
def db(app):
    con = connect(app.config["DATABASE"])
    yield con
    con.close()


def _ok_stock(app):
    """สโตร์เต็มทุกรายการ — กันแจ้งเตือน «ถึง Min» มาปนในการนับ"""
    from tests.envstore.helpers import SCENARIO
    stock(app, {k: 1000 for k in SCENARIO})


def _users(app):
    _ok_stock(app)
    from envstore.accounts import create_user
    con = connect(app.config["DATABASE"])
    ids = {"insp": create_user(con, username="insp1", name="ผู้ตรวจ", password="password123", role="inspector", unit="ผลิต 1"),
           "sv": create_user(con, username="sv1", name="หัวหน้า", password="password123", role="supervisor", unit="ผลิต 1"),
           "store": create_user(con, username="store1", name="สโตร์", password="password123", role="storekeeper")}
    con.close()
    return ids


def test_run_twice_same_day_no_duplicates(app, db):
    make_cabinet(app)
    _users(app)
    first = reminders.run(db, date(2026, 11, 3))
    assert first == 2                                   # ผู้ตรวจ + หัวหน้า ของหน่วยงาน
    assert reminders.run(db, date(2026, 11, 3)) == 0
    assert reminders.run(db, date(2026, 11, 4)) == 2     # วันที่ 4 = วันก่อนครบกำหนด (ตรวจ 1-5) → เตือน «ใกล้ครบกำหนด» ครั้งเดียว
    assert reminders.run(db, date(2026, 11, 4)) == 0


def test_overdue_after_due_day_includes_storekeeper(app, db):
    make_cabinet(app)
    ids = _users(app)
    reminders.run(db, date(2026, 11, 3))
    n = reminders.run(db, date(2026, 11, 10))
    assert n == 3
    assert reminders.run(db, date(2026, 11, 11)) == 0


def test_inactive_or_inspected_cabinet_not_reminded(app, db):
    cid = make_cabinet(app)
    _users(app)
    db.execute("UPDATE cabinets SET active=0 WHERE id=?", (cid,))
    assert reminders.run(db, date(2026, 11, 10)) == 0
    db.execute("UPDATE cabinets SET active=1 WHERE id=?", (cid,))
    counts, conds = full_counts(app, cid)
    inspections.submit(db, cid, None, counts, conds, [], "", today=date(2026, 11, 10))
    assert reminders.run(db, date(2026, 11, 10)) == 0


def test_pickup_eve_reminder_once(app, db):
    from datetime import timedelta
    cid = make_cabinet(app)
    ids = _users(app)
    counts, conds = full_counts(app, cid, {"ผ้าถู": 1})
    iid, _ = inspections.submit(db, cid, ids["insp"], counts, conds, [], "")
    rid = requisitions.ensure_for_inspection(db, iid, None)
    pickup_day = date.today() + timedelta(days=2)
    requisitions.set_pickup(db, rid, f"{pickup_day.isoformat()}T09:30", None)
    eve = pickup_day - timedelta(days=1)
    before = notify.unread_count(db, ids["store"])
    n = reminders.run(db, eve)
    assert n >= 3                                                      # ผู้ตรวจ + หัวหน้า + สโตร์ (+ เตือนอื่นที่ตรงวัน)
    assert notify.unread_count(db, ids["store"]) >= before + 1
    assert reminders.run(db, eve) == 0


def test_notifications_page_own_only_and_mark_read(app, db):
    ids = _users(app)
    notify.push(db, [ids["sv"]], "เรื่องของหัวหน้า", "/inspections", "k1")
    c = login(app, "viewer")
    assert "เรื่องของหัวหน้า" not in c.get("/notifications").get_data(as_text=True)
    sv = app.test_client()
    with sv.session_transaction() as s:
        s["uid"] = ids["sv"]
    html = sv.get("/").get_data(as_text=True)
    assert 'class="badge"' in html and "เรื่องของหัวหน้า" in sv.get("/notifications").get_data(as_text=True)
    sv.post("/notifications/read", data={"_csrf": csrf(sv)})
    assert notify.unread_count(db, ids["sv"]) == 0


def test_notification_link_is_internal_only(app, db):
    ids = _users(app)
    db.execute("INSERT INTO notifications(user_id, title, link, dedupe_key) VALUES(?,?,?,?)", (ids["sv"], "x", "//evil.com", "k-evil"))
    nid = db.execute("SELECT id FROM notifications WHERE dedupe_key='k-evil'").fetchone()[0]
    sv = app.test_client()
    with sv.session_transaction() as s:
        s["uid"] = ids["sv"]
    assert sv.get(f"/notifications/{nid}/go").headers["Location"] == "/notifications"


def test_low_stock_and_count_due_reminders_go_to_storekeeper_once(app, db):
    ids = _users(app)
    stock(app, {"ผ้าถู": 0})                                    # (สโตร์เต็มทุกรายการจาก _users — ที่นี่ไม่เพิ่มของ) ผ้าถูยังเต็ม 1000
    from envstore import ledger
    cloth = db.execute("SELECT id FROM items WHERE name_th LIKE 'ผ้าถู%'").fetchone()[0]
    ledger.issue(db, cloth, 950)                                 # เหลือ 50 < Min 100
    n = reminders.run(db, date(2026, 11, 26))
    assert n >= 2                                                # ถึง Min (สโตร์) + ถึงเวลานับสต็อก (สโตร์+แอดมิน)
    assert reminders.run(db, date(2026, 11, 26)) == 0
    titles = [r["title"] for r in db.execute("SELECT title FROM notifications WHERE user_id=?", (ids["store"],))]
    assert any("ต่ำกว่า Min" in t for t in titles) and any("นับสต็อก" in t for t in titles)
