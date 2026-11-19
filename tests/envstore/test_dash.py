import pytest

from envstore import dash
from envstore.db import connect
from tests.envstore.helpers import login, stock


@pytest.fixture
def db(app):
    con = connect(app.config["DATABASE"])
    yield con
    con.close()


def test_summary_counts_match_ledger(app, db):
    stock(app)
    s = dash.summary(db)
    assert (s["item_count"], s["at_min_count"], s["out_count"], s["open_rfq_count"]) == (11, 5, 1, 0)
    assert len(s["low_items"]) == 5 and s["low_items"][0]["name_th"].startswith("สายยาง")


def test_home_requires_login(app):
    r = app.test_client().get("/")
    assert r.status_code == 302


def test_home_hides_create_rfq_button_for_viewer(app):
    stock(app)
    assert "/rfq/suggest" not in login(app, "viewer").get("/").get_data(as_text=True)
    assert "/rfq/suggest" in login(app, "storekeeper").get("/").get_data(as_text=True)


def test_home_empty_store_shows_all_zero_without_error(app, db):
    s = dash.summary(db)
    assert s["out_count"] == 11
    assert login(app, "admin").get("/").status_code == 200
