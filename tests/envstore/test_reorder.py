import pytest

from envstore import ledger, reorder, rfq
from envstore.db import connect
from tests.envstore.helpers import stock


@pytest.fixture
def db(app):
    con = connect(app.config["DATABASE"])
    yield con
    con.close()


def test_suggests_only_items_at_or_below_min(app, db):
    stock(app)
    got = {s["name_th"].split(" ")[0]: s for s in reorder.suggestions(db)}
    assert {k: v["qty"] for k, v in got.items()} == {"ผ้าถู": 515, "ถุงมือยาง": 10, "สายยาง": 1, "โรลปลั๊กไฟ": 1, "ไฟฉาย": 1}
    assert got["โรลปลั๊กไฟ"]["reason"].startswith("ถึง Min") and got["สายยาง"]["reason"] == "หมด" and got["ผ้าถู"]["reason"].startswith("ต่ำกว่า Min")


def test_tube_with_blank_min_not_suggested_at_balance_1_but_at_0(app, db):
    ids = stock(app, {"สายยาง": 1})
    assert "สายยาง" not in {s["name_th"].split(" ")[0] for s in reorder.suggestions(db)}
    ledger.issue(db, ids["สายยาง"], 1)
    assert "สายยาง" in {s["name_th"].split(" ")[0] for s in reorder.suggestions(db)}


def test_on_order_reduces_and_removes_suggestion(app, db):
    stock(app)
    rid = rfq.create_from_suggestions(db, user_id=None)
    assert reorder.suggestions(db) == []
    line = db.execute("SELECT id FROM rfq_lines WHERE rfq_id=? AND qty=515", (rid,)).fetchone()[0]
    assert rfq.update_lines(db, rid, [{"line_id": line, "qty": "100"}]) == []          # ลดจำนวนที่ขอ → ส่วนที่เหลือต้องแนะนำอีก
    assert {s["name_th"].split(" ")[0]: s["qty"] for s in reorder.suggestions(db)} == {"ผ้าถู": 415}


def test_inactive_item_never_suggested(app, db):
    stock(app)
    db.execute("UPDATE items SET active=0 WHERE name_th LIKE 'ผ้าถู%'")
    assert "ผ้าถู" not in {s["name_th"].split(" ")[0] for s in reorder.suggestions(db)}
