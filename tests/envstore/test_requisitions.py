import pytest

from envstore import inspections, ledger, requisitions
from envstore.db import connect
from tests.envstore.conftest import csrf
from tests.envstore.helpers import full_counts, login, make_cabinet, sql, stock


@pytest.fixture
def db(app):
    con = connect(app.config["DATABASE"])
    yield con
    con.close()


def _confirmed(app, db, unit="ผลิต 1"):
    cid = make_cabinet(app, unit=unit)
    counts, conds = full_counts(app, cid, {"ผ้าถู": 38, "ถุงมือยาง": 1})
    iid, _ = inspections.submit(db, cid, None, counts, conds, [], "")
    return cid, iid


def test_sv_confirm_locks_and_creates_one_requisition(app, db):
    cid, iid = _confirmed(app, db)
    sv = {"id": None, "role": "supervisor", "unit": "ผลิต 1"}
    assert inspections.confirm(db, iid, sv) == []
    assert db.execute("SELECT status FROM inspections WHERE id=?", (iid,)).fetchone()[0] == "confirmed"
    assert db.execute("SELECT COUNT(*) FROM requisitions").fetchone()[0] == 1
    assert db.execute("SELECT COUNT(*) FROM requisition_lines").fetchone()[0] == 2
    assert inspections.confirm(db, iid, sv)                       # ครั้งที่สอง → ปฏิเสธ
    assert db.execute("SELECT COUNT(*) FROM requisitions").fetchone()[0] == 1


def test_request_button_then_confirm_still_one_requisition(app, db):
    cid, iid = _confirmed(app, db)
    c = login(app, "inspector")
    c.post(f"/inspections/{iid}/request", data={"_csrf": csrf(c)})
    inspections.confirm(db, iid, {"id": None, "role": "admin", "unit": ""})
    assert db.execute("SELECT COUNT(*) FROM requisitions").fetchone()[0] == 1


def test_other_unit_supervisor_cannot_confirm(app, db):
    cid, iid = _confirmed(app, db)
    assert inspections.confirm(db, iid, {"id": None, "role": "supervisor", "unit": "ผลิต 2"})
    assert inspections.confirm(db, iid, {"id": None, "role": "supervisor", "unit": ""})
    c = login(app, "supervisor", unit="ผลิต 2")
    c.post(f"/inspections/{iid}/confirm", data={"_csrf": csrf(c)})
    assert db.execute("SELECT status FROM inspections WHERE id=?", (iid,)).fetchone()[0] == "submitted"
    c2 = login(app, "supervisor", unit="ผลิต 1")
    c2.post(f"/inspections/{iid}/confirm", data={"_csrf": csrf(c2)})
    assert db.execute("SELECT status FROM inspections WHERE id=?", (iid,)).fetchone()[0] == "confirmed"


def test_no_shortage_no_requisition(app, db):
    cid = make_cabinet(app)
    counts, conds = full_counts(app, cid)
    iid, _ = inspections.submit(db, cid, None, counts, conds, [], "")
    inspections.confirm(db, iid, {"id": None, "role": "admin", "unit": ""})
    assert db.execute("SELECT COUNT(*) FROM requisitions").fetchone()[0] == 0


def _req(app, db):
    cid, iid = _confirmed(app, db)
    rid = requisitions.ensure_for_inspection(db, iid, None)
    lines = {l["name_th"].split(" ")[0]: l["id"] for l in requisitions.lines(db, rid)}
    return rid, lines


def test_partial_issue_and_status(app, db):
    ids = stock(app, {"ผ้าถู": 100, "ถุงมือยาง": 2})
    rid, lines = _req(app, db)
    assert requisitions.issue(db, rid, {lines["ผ้าถู"]: "12"}, user_id=None) == []
    assert requisitions.get(db, rid)["status"] == "open" and ledger.balance(db, ids["ผ้าถู"]) == 88
    assert requisitions.issue(db, rid, {lines["ถุงมือยาง"]: "3"}, user_id=None)                # ขอ 3 แต่มีแค่ 2
    assert requisitions.issue(db, rid, {lines["ถุงมือยาง"]: "2"}, user_id=None) == []
    assert requisitions.get(db, rid)["status"] == "open"                                        # ค้างอีก 1
    assert ledger.balance(db, ids["ถุงมือยาง"]) == 0


def test_issue_over_need_or_stock_rejected_nothing_written(app, db):
    ids = stock(app, {"ผ้าถู": 100, "ถุงมือยาง": 2})
    rid, lines = _req(app, db)
    n = db.execute("SELECT COUNT(*) FROM movements").fetchone()[0]
    errs = requisitions.issue(db, rid, {lines["ผ้าถู"]: "5", lines["ถุงมือยาง"]: "3"}, user_id=None)
    assert errs and db.execute("SELECT COUNT(*) FROM movements").fetchone()[0] == n
    assert requisitions.issue(db, rid, {lines["ผ้าถู"]: "13"}, user_id=None)                    # เกินที่ขอ (12)


@pytest.mark.parametrize("bad", ["0", "-1", "1.5", "x", "²", "1e3"])
def test_issue_bad_values(app, db, bad):
    stock(app, {"ผ้าถู": 100})
    rid, lines = _req(app, db)
    assert requisitions.issue(db, rid, {lines["ผ้าถู"]: bad}, user_id=None) and db.execute("SELECT COUNT(*) FROM requisition_lines WHERE qty_issued>0").fetchone()[0] == 0


def test_full_issue_then_pickup_then_confirm(app, db):
    stock(app, {"ผ้าถู": 100, "ถุงมือยาง": 5})
    rid, lines = _req(app, db)
    assert requisitions.issue(db, rid, {lines["ผ้าถู"]: "12", lines["ถุงมือยาง"]: "3"}, user_id=None) == []
    assert requisitions.get(db, rid)["status"] == "issued"
    assert requisitions.set_pickup(db, rid, "bad", None) and requisitions.set_pickup(db, rid, "2026-11-25T09:30", None) == []
    assert requisitions.get(db, rid)["pickup_at"] == "2026-11-25 09:30"
    assert requisitions.confirm_restock(db, rid, None) == [] and requisitions.get(db, rid)["status"] == "confirmed"
    assert requisitions.confirm_restock(db, rid, None)


def test_confirm_requires_some_issue_and_viewer_403(app, db):
    rid, lines = _req(app, db)
    assert requisitions.confirm_restock(db, rid, None)
    v = login(app, "viewer")
    assert v.post(f"/requisitions/{rid}/issue", data={"_csrf": csrf(v)}).status_code == 403
    assert v.get(f"/requisitions/{rid}").status_code == 200
