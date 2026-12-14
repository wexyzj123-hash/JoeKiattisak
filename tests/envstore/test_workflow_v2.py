from datetime import date, timedelta

import pytest

from envstore import appsettings, inspections, inspectors, intake, ledger, notify, reminders, requisitions
from envstore.accounts import create_user
from envstore.db import connect
from tests.envstore.conftest import csrf
from tests.envstore.helpers import full_counts, login, make_cabinet, sql, stock

PICKUP = "2026-12-04T09:30"


@pytest.fixture
def db(app):
    con = connect(app.config["DATABASE"])
    yield con
    con.close()


def _setup(app, db, with_stock=True):
    stock_ids = stock(app, {"ผ้าถู": 100, "ถุงมือยาง": 5}) if with_stock else {}
    cid = make_cabinet(app)
    store = create_user(db, username="stor", name="สโตร์", password="password123", role="storekeeper", email="store@aiat.co.th")
    sv = create_user(db, username="sv9", name="หัวหน้า", password="password123", role="supervisor", unit="ผลิต 1", email="sv@aiat.co.th")
    insp = create_user(db, username="insp9", name="ผู้ตรวจ", password="password123", role="inspector", unit="ผลิต 1")
    counts, conds = full_counts(app, cid, {"ผ้าถู": 38, "ถุงมือยาง": 1})
    iid, _ = inspections.submit(db, cid, insp, counts, conds, [], "")
    rid = db.execute("SELECT id FROM requisitions WHERE inspection_id=?", (iid,)).fetchone()[0]
    return {"cid": cid, "store": store, "sv": sv, "insp": insp, "iid": iid, "rid": rid, "stock": stock_ids}


def _qty(db, rid):
    return {l["name_th"].split(" ")[0]: l["id"] for l in requisitions.lines(db, rid)}


def test_requisition_created_automatically_when_inspection_submitted_and_storekeeper_notified(app, db):
    c = _setup(app, db)
    assert db.execute("SELECT status FROM requisitions WHERE id=?", (c["rid"],)).fetchone()[0] == "open"
    assert db.execute("SELECT COUNT(*) FROM notifications WHERE user_id=? AND title LIKE '%เตรียมของ%'", (c["store"],)).fetchone()[0] == 1
    assert db.execute("SELECT COUNT(*) FROM outbox WHERE channel='email' AND target='store@aiat.co.th'").fetchone()[0] >= 1
    assert db.execute("SELECT COUNT(*) FROM outbox WHERE channel='teams'").fetchone()[0] >= 1


def test_no_shortage_means_no_automatic_requisition(app, db):
    cid = make_cabinet(app)
    counts, conds = full_counts(app, cid)
    inspections.submit(db, cid, None, counts, conds, [], "")
    assert db.execute("SELECT COUNT(*) FROM requisitions").fetchone()[0] == 0


def test_prepare_cuts_stock_sets_pickup_and_emails_supervisor(app, db):
    c = _setup(app, db)
    lines = _qty(db, c["rid"])
    assert requisitions.prepare(db, c["rid"], {lines["ผ้าถู"]: "12", lines["ถุงมือยาง"]: "3"}, PICKUP, user_id=c["store"]) == []
    r = requisitions.get(db, c["rid"])
    assert r["status"] == "issued" and r["pickup_at"] == "2026-12-04 09:30" and r["prepared_by"] == c["store"]
    assert ledger.balance(db, c["stock"]["ผ้าถู"]) == 88 and ledger.balance(db, c["stock"]["ถุงมือยาง"]) == 2
    n = db.execute("SELECT title FROM notifications WHERE user_id=? AND title LIKE '%มารับวันที่ 04/12/2026 เวลา 09:30%'", (c["sv"],)).fetchone()
    assert n is not None
    assert db.execute("SELECT COUNT(*) FROM outbox WHERE channel='email' AND target='sv@aiat.co.th' AND subject LIKE '%มารับวันที่%'").fetchone()[0] == 1


def test_prepare_all_or_nothing_and_validation(app, db):
    c = _setup(app, db)
    lines = _qty(db, c["rid"])
    n = db.execute("SELECT COUNT(*) FROM movements").fetchone()[0]
    for bad_when in ("", "x", "2026-13-40T99:99"):
        assert requisitions.prepare(db, c["rid"], {lines["ผ้าถู"]: "1"}, bad_when, user_id=c["store"])
    assert requisitions.prepare(db, c["rid"], {lines["ผ้าถู"]: "5", lines["ถุงมือยาง"]: "99"}, PICKUP, user_id=c["store"])     # ถุงมือเกินที่ขอ
    assert requisitions.prepare(db, c["rid"], {}, PICKUP, user_id=c["store"])
    assert db.execute("SELECT COUNT(*) FROM movements").fetchone()[0] == n and requisitions.get(db, c["rid"])["status"] == "open"


def test_prepare_partial_triggers_buy_notice_with_item_list(app, db):
    c = _setup(app, db)
    lines = _qty(db, c["rid"])
    assert requisitions.prepare(db, c["rid"], {lines["ถุงมือยาง"]: "3"}, PICKUP, user_id=c["store"]) == []        # ผ้าถูไม่เตรียมให้ → ยังค้าง/ยอดต่ำกว่า Min
    t = [r["title"] for r in db.execute("SELECT title FROM notifications WHERE user_id=?", (c["store"],))]
    assert any("ต้องซื้อเติมสต็อก" in x and "ถุงมือยาง" in x for x in t)
    assert any("ยังไม่ครบ: ผ้าถู" in r["title"] for r in db.execute("SELECT title FROM notifications WHERE user_id=?", (c["sv"],)))


def test_resubmit_refused_after_prepare(app, db):
    c = _setup(app, db)
    lines = _qty(db, c["rid"])
    requisitions.prepare(db, c["rid"], {lines["ผ้าถู"]: "12"}, PICKUP, user_id=c["store"])
    counts, conds = full_counts(app, c["cid"])
    assert inspections.submit(db, c["cid"], c["insp"], counts, conds, [], "")[0] == 0


def _slip_t(app, db, rid):
    r = requisitions.get(db, rid)
    return requisitions.slip_token(app.config["SECRET_KEY"], rid, r["number"])


def test_slip_requires_token_and_login_and_shows_qr(app, db):
    c = _setup(app, db)
    lines = _qty(db, c["rid"])
    requisitions.prepare(db, c["rid"], {lines["ผ้าถู"]: "12"}, PICKUP, user_id=c["store"])
    t = _slip_t(app, db, c["rid"])
    sv = login(app, "supervisor", unit="ผลิต 1")
    assert sv.get(f"/slip/{c['rid']}").status_code == 404
    assert sv.get(f"/slip/{c['rid']}?t=wrong").status_code == 404
    assert sv.get(f"/slip/{c['rid']}?t=%E0%B8%81").status_code == 404
    html = sv.get(f"/slip/{c['rid']}?t={t}").get_data(as_text=True)
    assert "<svg" in html and "ยืนยันรับของตามบิลนี้" in html
    assert app.test_client().get(f"/slip/{c['rid']}?t={t}").status_code == 302


def test_slip_receive_rules(app, db):
    c = _setup(app, db)
    lines = _qty(db, c["rid"])
    store = login(app, "storekeeper")
    requisitions.prepare(db, c["rid"], {lines["ผ้าถู"]: "12"}, PICKUP, user_id=store.uid)
    t = _slip_t(app, db, c["rid"])
    other = login(app, "supervisor", unit="ผลิต 2")
    other.post(f"/slip/{c['rid']}/receive", data={"_csrf": csrf(other), "t": t})
    assert requisitions.get(db, c["rid"])["received_at"] is None
    store.post(f"/slip/{c['rid']}/receive", data={"_csrf": csrf(store), "t": t})                 # ผู้จ่ายยืนยันรับเองไม่ได้
    assert requisitions.get(db, c["rid"])["received_at"] is None
    sv = login(app, "supervisor", unit="ผลิต 1")
    sv.post(f"/slip/{c['rid']}/receive", data={"_csrf": csrf(sv), "t": "bad"})
    assert requisitions.get(db, c["rid"])["received_at"] is None
    sv.post(f"/slip/{c['rid']}/receive", data={"_csrf": csrf(sv), "t": t})
    assert requisitions.get(db, c["rid"])["received_by"] == sv.uid
    assert "ยืนยันรับของไปแล้ว" in sv.post(f"/slip/{c['rid']}/receive", data={"_csrf": csrf(sv), "t": t}, follow_redirects=True).get_data(as_text=True)


def test_my_requisitions_list_is_limited_to_own_unit_and_shows_items_and_howto(app, db):
    c = _setup(app, db)
    mine = login(app, "inspector", unit="ผลิต 1").get("/requisitions").get_data(as_text=True)
    assert "ผ้าถู 12" in mine and "ถุงมือยาง 3" in mine and "วิธีเบิกของ" in mine
    assert "RQ-" not in login(app, "inspector", unit="ผลิต 2").get("/requisitions").get_data(as_text=True)
    assert "RQ-" in login(app, "storekeeper").get("/requisitions").get_data(as_text=True)


def test_refill_confirmed_at_cabinet_page(app, db):
    c = _setup(app, db)
    lines = _qty(db, c["rid"])
    requisitions.prepare(db, c["rid"], {lines["ผ้าถู"]: "12", lines["ถุงมือยาง"]: "3"}, PICKUP, user_id=c["store"])
    from tests.envstore.helpers import token
    insp = login(app, "inspector", unit="ผลิต 1")
    html = insp.get(f"/inspect/1-C2?t={token(app)}").get_data(as_text=True)
    assert "ยืนยันเติมของที่ตู้นี้แล้ว" in html
    insp.post(f"/requisitions/{c['rid']}/confirm", data={"_csrf": csrf(insp)})
    assert requisitions.get(db, c["rid"])["status"] == "confirmed"


def test_schedule_reminders_inspection_window_issue_notice_overdue_buy_and_pickup_today(app, db):
    c = _setup(app, db)
    assert appsettings.get_int(db, "inspection_due_day", 1, 28) == 5 and appsettings.get_int(db, "issue_due_day", 1, 28) == 10
    titles = lambda uid: [r["title"] for r in db.execute("SELECT title FROM notifications WHERE user_id=?", (uid,))]
    reminders.run(db, date(2026, 11, 8))                                              # เหลือ 2 วันถึงวันที่ 10
    assert any("ใกล้ครบกำหนดตัดจ่าย" in t for t in titles(c["store"]))
    reminders.run(db, date(2026, 11, 10))
    t = titles(c["store"])
    assert any("เลยกำหนดตัดจ่าย" in x for x in t) and any("ต้องซื้อเติมสต็อก" in x for x in t)
    assert reminders.run(db, date(2026, 11, 10)) == 0
    lines = _qty(db, c["rid"])
    requisitions.prepare(db, c["rid"], {lines["ผ้าถู"]: "12"}, "2026-11-12T09:00", user_id=c["store"])
    reminders.run(db, date(2026, 11, 12))
    assert any("วันนี้มารับของ" in x for x in titles(c["sv"]))


def test_registry_inspectors_with_email_get_inspection_reminders_by_email(app, db):
    make_cabinet(app)
    assert inspectors.upsert(db, "EMP123", "สมชาย", "ผลิต 1", email="somchai@aiat.co.th") is None
    reminders.run(db, date(2026, 11, 2))
    assert db.execute("SELECT COUNT(*) FROM outbox WHERE target='somchai@aiat.co.th'").fetchone()[0] == 1
    reminders.run(db, date(2026, 11, 2))
    assert db.execute("SELECT COUNT(*) FROM outbox WHERE target='somchai@aiat.co.th'").fetchone()[0] == 1
    assert inspectors.upsert(db, "EMP124", "x", "u", email="not-an-email")


def test_forms_choice_values_are_parsed_to_employee_id_and_name(db):
    for v in ("EMP123 — สมชาย ใจดี", "EMP123 - สมชาย ใจดี", "EMP123"):
        n = intake.normalize(db, {"ผู้ตรวจ": "x", "รหัสพนักงาน": v})
        assert n["employee_id"] == "EMP123"
    n = intake.normalize(db, {"รหัสพนักงาน": "EMP123 — สมชาย ใจดี"})
    assert n["name"] == "สมชาย ใจดี"


def test_inspector_choices_download(app, db):
    inspectors.upsert(db, "EMP2", "บ", "u")
    inspectors.upsert(db, "EMP1", "ก", "u")
    inspectors.upsert(db, "EMP3", "ค", "u", active=0)
    body = login(app, "storekeeper").get("/admin/inspectors/choices.txt").get_data(as_text=True)
    assert body == "EMP1 — ก\nEMP2 — บ\n"
    assert login(app, "viewer").get("/admin/inspectors/choices.txt").status_code == 403


def test_settings_new_keys_validation(app, db):
    a = login(app, "admin")
    base = {"_csrf": csrf(a), "inspection_due_day": "5", "count_due_day": "25"}
    a.post("/admin/settings", data={**base, "issue_due_day": "12", "issue_notice_days": "3", "withdraw_howto": "มารับที่สโตร์"})
    assert appsettings.get_int(db, "issue_due_day", 1, 28) == 12 and appsettings.get(db, "withdraw_howto") == "มารับที่สโตร์"
    a.post("/admin/settings", data={**base, "issue_due_day": "99", "issue_notice_days": "x", "withdraw_howto": "y" * 900})
    assert appsettings.get_int(db, "issue_due_day", 1, 28) == 12
