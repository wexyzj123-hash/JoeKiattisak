import re

import pytest

from envstore import reorder, rfq
from envstore.db import connect
from tests.envstore.conftest import csrf
from tests.envstore.helpers import login, sql, stock


@pytest.fixture
def db(app):
    con = connect(app.config["DATABASE"])
    yield con
    con.close()


def test_create_from_suggestions_makes_draft_with_lines_and_number_format(app, db):
    stock(app)
    rid = rfq.create_from_suggestions(db, user_id=None)
    r = rfq.get(db, rid)
    assert r["status"] == "draft" and re.match(r"^RFQ-\d{4}-0001$", r["number"]) and len(rfq.lines(db, rid)) == 5
    stock(app, {"ผ้าถู": 1})                                    # ผ้าถูยังเหลือน้อย แต่ถูกขอไว้แล้ว → ต้องไม่ซ้ำ
    db.execute("UPDATE rfq_lines SET qty=1 WHERE rfq_id=? AND item_id=(SELECT id FROM items WHERE name_th LIKE 'ผ้าถู%')", (rid,))
    rid2 = rfq.create_from_suggestions(db, user_id=None)
    assert rfq.get(db, rid2)["number"].endswith("-0002")


def test_double_create_does_not_duplicate_lines(app, db):
    stock(app)
    rfq.create_from_suggestions(db, user_id=None)
    with pytest.raises(ValueError, match="ไม่มีรายการที่ต้องขอราคา"):
        rfq.create_from_suggestions(db, user_id=None)
    assert db.execute("SELECT COUNT(*) FROM rfqs").fetchone()[0] == 1 and db.execute("SELECT COUNT(*) FROM rfq_lines").fetchone()[0] == 5


def test_update_lines_rejects_bad_qty_and_over_length_and_changes_nothing(app, db):
    stock(app)
    rid = rfq.create_from_suggestions(db, user_id=None)
    ids = [l["id"] for l in rfq.lines(db, rid)]
    before = [(l["qty"], l["brand_wanted"]) for l in rfq.lines(db, rid)]
    bad = [{"line_id": ids[0], "qty": "5", "brand_wanted": "ok"}, {"line_id": ids[1], "qty": "-2"}]
    assert rfq.update_lines(db, rid, bad)
    assert rfq.update_lines(db, rid, [{"line_id": ids[0], "qty": "5", "brand_wanted": "x" * 301}])
    for q in ("0", "1.5", "abc", "1e9", ""):
        assert rfq.update_lines(db, rid, [{"line_id": ids[0], "qty": q}])
    assert [(l["qty"], l["brand_wanted"]) for l in rfq.lines(db, rid)] == before


def test_lines_locked_after_sent_and_send_requires_a_line(app, db):
    stock(app)
    rid = rfq.create_from_suggestions(db, user_id=None)
    rfq.mark_sent(db, rid, "Maker A")
    assert rfq.update_lines(db, rid, [{"line_id": rfq.lines(db, rid)[0]["id"], "qty": "9"}])
    db.execute("INSERT INTO rfqs(number) VALUES('X-1')")
    with pytest.raises(ValueError):
        rfq.mark_sent(db, db.execute("SELECT id FROM rfqs WHERE number='X-1'").fetchone()[0], "")


def test_cancel_releases_on_order(app, db):
    stock(app)
    rid = rfq.create_from_suggestions(db, user_id=None)
    assert reorder.suggestions(db) == []
    rfq.cancel(db, rid)
    assert len(reorder.suggestions(db)) == 5


def test_rfq_page_escapes_brand_and_spec_html(app):
    stock(app)
    c = login(app, "storekeeper")
    c.post("/rfq/new", data={"_csrf": csrf(c)})
    rid = sql(app, "SELECT id FROM rfqs")[0]["id"]
    line = sql(app, "SELECT id FROM rfq_lines")[0]["id"]
    c.post(f"/rfq/{rid}/lines", data={"_csrf": csrf(c), "line_id": line, f"brand_{line}": "<script>alert(1)</script>", f"spec_{line}": "<b>s</b>", f"qty_{line}": "3"})
    html = c.get(f"/rfq/{rid}").get_data(as_text=True)
    assert "<script>alert(1)</script>" not in html and "&lt;script&gt;" in html and "<b>s</b>" not in html


def test_viewer_cannot_post_rfq_403(app):
    c = login(app, "viewer")
    assert c.post("/rfq/new", data={"_csrf": csrf(c)}).status_code == 403
    assert c.get("/rfq").status_code == 200
