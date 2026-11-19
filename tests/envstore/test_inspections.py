import pytest

from envstore import inspections
from envstore.db import connect
from tests.envstore.conftest import csrf
from tests.envstore.helpers import full_counts, login, make_cabinet, sql, token


@pytest.fixture
def db(app):
    con = connect(app.config["DATABASE"])
    yield con
    con.close()


def test_submit_ok_and_shortages(app, db):
    cid = make_cabinet(app)
    counts, conds = full_counts(app, cid, {"ผ้าถู": 38, "ถุงมือยาง": 1})
    iid, errs = inspections.submit(db, cid, None, counts, conds, ["sign"], "ok")
    assert errs == [] and {s["name_th"].split(" ")[0]: s["qty"] for s in inspections.shortages(db, iid)} == {"ผ้าถู": 12, "ถุงมือยาง": 3}


def test_resubmit_supersedes_earlier_keeps_one_active(app, db):
    cid = make_cabinet(app)
    c1, k = full_counts(app, cid)
    a, _ = inspections.submit(db, cid, None, c1, k, [], "")
    b, _ = inspections.submit(db, cid, None, c1, k, [], "")
    st = {r["id"]: r["status"] for r in db.execute("SELECT id, status FROM inspections")}
    assert st == {a: "superseded", b: "submitted"}


@pytest.mark.parametrize("bad", ["", "-1", "1.5", "x", "²", "1000001"])
def test_bad_qty_writes_nothing(app, db, bad):
    cid = make_cabinet(app)
    counts, conds = full_counts(app, cid)
    counts[next(iter(counts))] = bad
    iid, errs = inspections.submit(db, cid, None, counts, conds, [], "")
    assert iid == 0 and errs and db.execute("SELECT COUNT(*) FROM inspections").fetchone()[0] == 0


def test_zero_count_allowed_and_condition_required_for_non_consumable(app, db):
    cid = make_cabinet(app)
    counts, conds = full_counts(app, cid, {"พลั่ว": 0})
    assert inspections.submit(db, cid, None, counts, conds, [], "")[0] > 0
    shovel = db.execute("SELECT id FROM items WHERE name_th LIKE 'พลั่ว%'").fetchone()[0]
    conds.pop(shovel)
    iid, errs = inspections.submit(db, cid, None, counts, conds, [], "")
    assert iid == 0 and any("สภาพ" in e for e in errs)


def test_submit_after_confirmed_refused(app, db):
    cid = make_cabinet(app)
    counts, conds = full_counts(app, cid)
    iid, _ = inspections.submit(db, cid, None, counts, conds, [], "")
    admin = db.execute("SELECT 1").fetchone() and {"id": None, "role": "admin", "unit": ""}
    assert inspections.confirm(db, iid, admin) == []
    iid2, errs = inspections.submit(db, cid, None, counts, conds, [], "")
    assert iid2 == 0 and "ยืนยันผลตรวจแล้ว" in errs[0]


def test_inactive_cabinet_refused(app, db):
    cid = make_cabinet(app)
    db.execute("UPDATE cabinets SET active=0 WHERE id=?", (cid,))
    assert inspections.submit(db, cid, None, {}, {}, [], "")[0] == 0


def test_inspect_page_requires_valid_token_and_login(app):
    make_cabinet(app)
    c = login(app, "inspector")
    assert c.get("/inspect/1-C2").status_code == 403
    assert c.get("/inspect/1-C2?t=wrong").status_code == 403
    assert c.get(f"/inspect/1-C2?t={token(app)}").status_code == 200
    assert app.test_client().get(f"/inspect/1-C2?t={token(app)}").status_code == 302
    assert login(app, "viewer").get(f"/inspect/1-C2?t={token(app)}").status_code == 403


def test_inspect_post_flow_and_escaping(app):
    cid = make_cabinet(app)
    c = login(app, "inspector")
    counts, conds = full_counts(app, cid)
    data = {"_csrf": csrf(c), "t": token(app), "note": "<script>alert(1)</script>"}
    data.update({f"cnt_{k}": v for k, v in counts.items()})
    data.update({f"cond_{k}": v for k, v in conds.items()})
    r = c.post("/inspect/1-C2", data=data, follow_redirects=True)
    html = r.get_data(as_text=True)
    assert "&lt;script&gt;" in html and "<script>alert(1)</script>" not in html
    bad = dict(data); bad["t"] = "nope"
    assert c.post("/inspect/1-C2", data=bad).status_code == 403
