from envstore.db import connect
from tests.envstore.conftest import csrf
from tests.envstore.helpers import login, sql


def test_seed_has_11_items_with_regulation_values(app):
    rows = sql(app, "SELECT name_th, unit, min_qty, max_qty, consumable FROM items ORDER BY sort")
    assert len(rows) == 11
    by = {r["name_th"].split(" ")[0]: r for r in rows}
    assert (by["ผ้าถู"]["min_qty"], by["ผ้าถู"]["max_qty"], by["ผ้าถู"]["consumable"]) == (100, 600, 1)
    assert by["สายยาง"]["min_qty"] is None and by["สายยาง"]["max_qty"] == 1
    assert by["สลิงผ้าใบ"]["min_qty"] is None
    assert (by["กระสอบทราย"]["min_qty"], by["กระสอบทราย"]["max_qty"]) == (200, 600)
    assert by["พลั่ว"]["consumable"] == 0


def test_seed_is_idempotent_on_second_ensure_schema(app):
    from envstore.schema import ensure_schema
    con = connect(app.config["DATABASE"])
    ensure_schema(con)
    assert con.execute("SELECT COUNT(*) FROM items").fetchone()[0] == 11


def _post_item(c, **over):
    data = {"_csrf": csrf(c), "code": "EQ-99", "name_th": "ทดสอบ", "unit": "ชิ้น", "min_qty": "", "max_qty": "5"}
    data.update(over)
    return c.post("/admin/items", data=data)


def test_blank_min_saved_as_null_and_effective_min_zero(app):
    c = login(app, "admin")
    _post_item(c)
    row = sql(app, "SELECT * FROM items WHERE code='EQ-99'")[0]
    assert row["min_qty"] is None
    from envstore.items import effective_min
    assert effective_min(row) == 0


def test_max_below_min_rejected(app):
    c = login(app, "admin")
    _post_item(c, min_qty="5", max_qty="3")
    assert sql(app, "SELECT * FROM items WHERE code='EQ-99'") == []


def test_max_zero_rejected(app):
    c = login(app, "admin")
    _post_item(c, max_qty="0")
    assert sql(app, "SELECT * FROM items WHERE code='EQ-99'") == []


def test_duplicate_code_case_insensitive_rejected(app):
    c = login(app, "admin")
    _post_item(c, code="eq-01")
    assert sql(app, "SELECT COUNT(*) c FROM items")[0]["c"] == 11


def test_item_name_with_script_tag_is_escaped_in_admin_page(app):
    c = login(app, "admin")
    _post_item(c, name_th="<script>alert(1)</script>")
    html = c.get("/admin/items").get_data(as_text=True)
    assert "<script>alert(1)</script>" not in html and "&lt;script&gt;" in html


def test_storekeeper_cannot_open_items_admin_403(app):
    assert login(app, "storekeeper").get("/admin/items").status_code == 403
