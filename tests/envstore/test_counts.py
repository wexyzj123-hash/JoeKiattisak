import pytest

from envstore import counts, ledger
from envstore.db import connect


@pytest.fixture
def db(app):
    con = connect(app.config["DATABASE"])
    yield con
    con.close()


def _id(db, prefix):
    return db.execute("SELECT id FROM items WHERE name_th LIKE ?", (prefix + "%",)).fetchone()[0]


def _n(db, table):
    return db.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]


def test_count_matching_system_writes_line_but_no_movement(db):
    i = _id(db, "พลั่ว")
    ledger.receive(db, i, 2)
    cid, errs = counts.record_count(db, {i: "2"}, reasons={}, user_id=None, count_date="2026-11-19")
    assert errs == [] and _n(db, "stock_count_lines") == 1 and _n(db, "movements") == 1


def test_count_difference_creates_count_adjust_movement_and_new_balance_equals_counted(db):
    i = _id(db, "พลั่ว")
    ledger.receive(db, i, 2)
    cid, errs = counts.record_count(db, {i: "5"}, reasons={i: "พบของในตู้เพิ่ม"}, user_id=None, count_date="2026-11-19")
    assert errs == [] and ledger.balance(db, i) == 5
    assert db.execute("SELECT kind, qty FROM movements ORDER BY id DESC").fetchone()[:] == ("count_adjust", 3)


def test_difference_without_reason_saves_nothing(db):
    i = _id(db, "พลั่ว")
    ledger.receive(db, i, 2)
    cid, errs = counts.record_count(db, {i: "1"}, reasons={i: " "}, user_id=None, count_date="2026-11-19")
    assert cid == 0 and errs and _n(db, "stock_counts") == 0 and _n(db, "movements") == 1


def test_blank_entries_are_skipped(db):
    i, j = _id(db, "พลั่ว"), _id(db, "ผ้าถู")
    cid, errs = counts.record_count(db, {i: "", j: "0"}, reasons={}, user_id=None, count_date="2026-11-19")
    assert errs == [] and _n(db, "stock_count_lines") == 1


@pytest.mark.parametrize("bad", ["-3", "2.5", "x", "1000001"])
def test_counted_value_validation(db, bad):
    i = _id(db, "พลั่ว")
    cid, errs = counts.record_count(db, {i: bad}, reasons={}, user_id=None, count_date="2026-11-19")
    assert cid == 0 and errs and _n(db, "stock_counts") == 0


def test_count_page_reasons_escaped(app, db):
    from tests.envstore.conftest import csrf
    from tests.envstore.helpers import login
    c = login(app, "storekeeper")
    i = _id(db, "พลั่ว")
    r = c.post("/store/count", data={"_csrf": csrf(c), f"counted_{i}": "3", f"reason_{i}": "<b>x</b>"}, follow_redirects=True)
    html = r.get_data(as_text=True)
    assert "&lt;b&gt;x&lt;/b&gt;" in html and "<b>x</b>" not in html
