import pytest

from envstore import ledger, rfq
from envstore.db import connect
from tests.envstore.helpers import stock


@pytest.fixture
def db(app):
    con = connect(app.config["DATABASE"])
    yield con
    con.close()


@pytest.fixture
def sent(app, db):
    ids = stock(app)
    rid = rfq.create_from_suggestions(db, user_id=None)
    rfq.mark_sent(db, rid, "Maker A")
    by = {l["name_th"].split(" ")[0]: l["id"] for l in rfq.lines(db, rid)}
    return rid, by, ids


def test_receive_partial_updates_balance_and_keeps_status_sent(db, sent):
    rid, by, ids = sent
    assert rfq.receive_lines(db, rid, {by["ผ้าถู"]: "100"}, user_id=None) == []
    assert ledger.balance(db, ids["ผ้าถู"]) == 185 and rfq.get(db, rid)["status"] == "sent"


def test_receive_all_lines_sets_status_received_and_closed_at(db, sent):
    rid, by, ids = sent
    qtys = {l["id"]: str(l["qty"]) for l in rfq.lines(db, rid)}
    assert rfq.receive_lines(db, rid, qtys, user_id=None) == []
    r = rfq.get(db, rid)
    assert r["status"] == "received" and r["closed_at"]
    assert ledger.balance(db, ids["ผ้าถู"]) == 600


def test_receive_more_than_remaining_rejected_nothing_written(db, sent):
    rid, by, ids = sent
    n = db.execute("SELECT COUNT(*) FROM movements").fetchone()[0]
    errs = rfq.receive_lines(db, rid, {by["ผ้าถู"]: "10", by["ถุงมือยาง"]: "999"}, user_id=None)
    assert errs and db.execute("SELECT COUNT(*) FROM movements").fetchone()[0] == n
    assert db.execute("SELECT SUM(received_qty) FROM rfq_lines").fetchone()[0] == 0


@pytest.mark.parametrize("bad", ["0", "-1", "1.5", "abc"])
def test_receive_bad_values_rejected(db, sent, bad):
    rid, by, ids = sent
    assert rfq.receive_lines(db, rid, {by["ผ้าถู"]: bad}, user_id=None)
    assert db.execute("SELECT SUM(received_qty) FROM rfq_lines").fetchone()[0] == 0


def test_receive_on_draft_or_cancelled_rejected(app, db):
    stock(app)
    rid = rfq.create_from_suggestions(db, user_id=None)
    line = rfq.lines(db, rid)[0]["id"]
    assert rfq.receive_lines(db, rid, {line: "1"}, user_id=None)
    rfq.cancel(db, rid)
    assert rfq.receive_lines(db, rid, {line: "1"}, user_id=None)


def test_close_requires_reason_and_stops_on_order(db, sent):
    from envstore import reorder
    rid, by, ids = sent
    with pytest.raises(ValueError):
        rfq.close(db, rid, " ")
    rfq.close(db, rid, "ผู้ขายไม่มีของ")
    assert rfq.get(db, rid)["status"] == "closed" and len(reorder.suggestions(db)) == 5


def test_received_rfq_returns_item_to_normal_status_in_store_page(app, db, sent):
    from tests.envstore.helpers import login
    rid, by, ids = sent
    rfq.receive_lines(db, rid, {l["id"]: str(l["qty"]) for l in rfq.lines(db, rid)}, user_id=None)
    html = login(app, "viewer").get("/store").get_data(as_text=True)
    assert 'st-warn' not in html and 'st-bad' not in html
