import pytest

from envstore import appsettings, inspections, ledger, requisitions
from envstore.db import connect
from tests.envstore.conftest import csrf
from tests.envstore.helpers import full_counts, login, make_cabinet, sql, stock


@pytest.fixture
def db(app):
    con = connect(app.config["DATABASE"])
    yield con
    con.close()


def _req(app, db, issue_all=False, unit="ผลิต 1", inspector=None):
    cid = make_cabinet(app, unit=unit)
    counts, conds = full_counts(app, cid, {"ผ้าถู": 38})
    iid, _ = inspections.submit(db, cid, inspector, counts, conds, [], "")
    rid = requisitions.ensure_for_inspection(db, iid, None)
    return cid, iid, rid


def test_restock_confirm_rules(app, db):
    stock(app, {"ผ้าถู": 100})
    store = login(app, "storekeeper")
    insp = login(app, "inspector", unit="ผลิต 1")
    cid, iid, rid = _req(app, db, inspector=insp.uid)
    line = requisitions.lines(db, rid)[0]["id"]
    assert requisitions.issue(db, rid, {line: "12"}, user_id=store.uid) == []
    row = lambda uid, role, unit="": {"id": uid, "role": role, "unit": unit}
    assert requisitions.confirm_restock(db, rid, row(store.uid, "storekeeper"))                       # ผู้จ่ายยืนยันเองไม่ได้
    assert requisitions.confirm_restock(db, rid, row(9999, "inspector", "ผลิต 2"))                     # คนละหน่วยงาน
    assert requisitions.confirm_restock(db, rid, row(insp.uid, "inspector", "ผลิต 1")) == []


def test_partial_issue_confirm_requires_ack(app, db):
    stock(app, {"ผ้าถู": 100})
    cid, iid, rid = _req(app, db)
    line = requisitions.lines(db, rid)[0]["id"]
    requisitions.issue(db, rid, {line: "5"}, user_id=None)
    adm = {"id": login(app, "admin").uid, "role": "admin", "unit": ""}
    assert "ยังจ่ายของไม่ครบ" in requisitions.confirm_restock(db, rid, adm)[0]
    assert requisitions.confirm_restock(db, rid, adm, accept_partial=True) == []


def test_settings_page_validation_and_use(app, db):
    c = login(app, "admin")
    c.post("/admin/settings", data={"_csrf": csrf(c), "inspection_due_day": "10", "count_due_day": "20", "public_url": "http://10.0.0.5:5300/"})
    assert (appsettings.get_int(db, "inspection_due_day", 1, 28), appsettings.get(db, "public_url")) == (10, "http://10.0.0.5:5300")
    c.post("/admin/settings", data={"_csrf": csrf(c), "inspection_due_day": "99", "count_due_day": "x", "public_url": "javascript:1"})
    assert appsettings.get_int(db, "inspection_due_day", 1, 28) == 10
    cid = make_cabinet(app)
    assert "http://10.0.0.5:5300/inspect/" in c.get(f"/admin/cabinets/{cid}/qr").get_data(as_text=True)
    assert login(app, "storekeeper").get("/admin/settings").status_code == 403


def test_reopen_confirmed_inspection_with_reason(app, db):
    cid = make_cabinet(app)
    counts, conds = full_counts(app, cid, {"ผ้าถู": 38})
    iid, _ = inspections.submit(db, cid, None, counts, conds, [], "")
    adm = {"id": login(app, "admin").uid, "role": "admin", "unit": ""}
    inspections.confirm(db, iid, adm)
    store = {"id": login(app, "storekeeper").uid, "role": "storekeeper", "unit": ""}
    assert inspections.reopen(db, iid, store, " ")
    assert inspections.reopen(db, iid, {"id": 6, "role": "supervisor", "unit": "ผลิต 1"}, "แก้ไข")        # สิทธิ์ไม่พอ
    assert inspections.reopen(db, iid, store, "นับผิด") == []
    assert db.execute("SELECT status FROM inspections WHERE id=?", (iid,)).fetchone()[0] == "submitted"
    assert db.execute("SELECT status FROM requisitions").fetchone()[0] == "cancelled"
    assert [e["kind"] for e in inspections.events(db, iid)] == ["confirmed", "reopened"]
    inspections.confirm(db, iid, adm)                                                                    # ยืนยันใหม่ได้ ใบขอเบิกใหม่ไม่ซ้ำ UNIQUE → ใช้ใบเดิม
    assert db.execute("SELECT COUNT(*) FROM requisitions").fetchone()[0] == 1


def test_reopen_refused_after_issue(app, db):
    stock(app, {"ผ้าถู": 100})
    cid, iid, rid = _req(app, db)
    adm = {"id": login(app, "admin").uid, "role": "admin", "unit": ""}
    inspections.confirm(db, iid, adm)
    line = requisitions.lines(db, rid)[0]["id"]
    requisitions.issue(db, rid, {line: "5"}, user_id=None)
    assert inspections.reopen(db, iid, adm, "x") and db.execute("SELECT status FROM inspections WHERE id=?", (iid,)).fetchone()[0] == "confirmed"


def test_missing_condition_with_full_count_rejected(app, db):
    cid = make_cabinet(app)
    counts, conds = full_counts(app, cid)
    shovel = db.execute("SELECT id FROM items WHERE name_th LIKE 'พลั่ว%'").fetchone()[0]
    conds[shovel] = "missing"
    iid, errs = inspections.submit(db, cid, None, counts, conds, [], "")
    assert iid == 0 and any("ไม่มีในตู้" in e for e in errs)


def test_inspection_confirm_notifies_inspector_and_print_sheet(app, db):
    insp = login(app, "inspector", unit="ผลิต 1")
    cid = make_cabinet(app)
    counts, conds = full_counts(app, cid)
    iid, _ = inspections.submit(db, cid, insp.uid, counts, conds, ["sign"], "<b>x</b>")
    inspections.confirm(db, iid, {"id": login(app, "admin").uid, "role": "admin", "unit": ""})
    assert db.execute("SELECT COUNT(*) FROM notifications WHERE user_id=? AND title LIKE '%ยืนยันผลตรวจ%'", (insp.uid,)).fetchone()[0] == 1
    html = login(app, "viewer").get(f"/inspections/{iid}/print").get_data(as_text=True)
    assert "ลงชื่อ" in html and "&lt;b&gt;x&lt;/b&gt;" in html and 'class="sidebar"' not in html


def test_qr_sheet_lists_active_cabinets(app):
    make_cabinet(app, "1-C2")
    html = login(app, "admin").get("/admin/cabinets/qr-sheet").get_data(as_text=True)
    assert "1-C2" in html and "<svg" in html
    assert login(app, "viewer").get("/admin/cabinets/qr-sheet").status_code == 403
