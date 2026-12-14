from envstore import ledger
from envstore.db import connect
from tests.envstore.conftest import csrf
from tests.envstore.helpers import login, sql


def _id(app, prefix):
    return sql(app, "SELECT id FROM items WHERE name_th LIKE ?", (prefix + "%",))[0]["id"]


def test_store_page_lists_11_items_with_status_text(app):
    html = login(app, "viewer").get("/store").get_data(as_text=True)
    assert html.count("/store/items/") == 11 and "หมด" in html


def test_issue_form_rejects_excess_with_thai_message_and_no_movement(app):
    c = login(app, "storekeeper")
    iid = _id(app, "พลั่ว")
    con = connect(app.config["DATABASE"]); ledger.receive(con, iid, 1); con.close()
    r = c.post("/store/issue", data={"_csrf": csrf(c), "item_id": iid, "qty": "5"})
    assert "คงเหลือเพียง 1" in r.get_data(as_text=True)
    assert sql(app, "SELECT COUNT(*) c FROM movements")[0]["c"] == 1


def test_receive_then_history_shows_row(app):
    c = login(app, "storekeeper")
    iid = _id(app, "พลั่ว")
    c.post("/store/receive", data={"_csrf": csrf(c), "item_id": iid, "qty": "2", "note": "ล็อต A"})
    html = c.get(f"/store/items/{iid}").get_data(as_text=True)
    assert "รับเข้า" in html and "ล็อต A" in html and "+2" in html


def test_bad_qty_rejected_on_receive_and_issue(app):
    c = login(app, "storekeeper")
    iid = _id(app, "พลั่ว")
    for kind in ("receive", "issue"):
        for bad in ("0", "-1", "1.5", "abc", "1e9", ""):
            c.post(f"/store/{kind}", data={"_csrf": csrf(c), "item_id": iid, "qty": bad})
    assert sql(app, "SELECT COUNT(*) c FROM movements")[0]["c"] == 0


def test_viewer_can_see_store_but_not_post_receive_403(app):
    c = login(app, "viewer")
    assert c.get("/store").status_code == 200
    assert c.post("/store/receive", data={"_csrf": csrf(c), "item_id": 1, "qty": "1"}).status_code == 403
