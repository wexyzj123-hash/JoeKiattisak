import re

from tests.envstore.conftest import csrf
from tests.envstore.helpers import login, sql, stock


def _item_form(c, **over):
    d = {"_csrf": csrf(c), "code": "EQ-98", "name_th": "ทดสอบ", "unit": "ชิ้น", "min_qty": "", "max_qty": "5", "sort": ""}
    d.update(over)
    return c.post("/admin/items", data=d)


def test_unicode_digits_in_item_form_do_not_500(app):
    c = login(app, "admin")
    for over in ({"min_qty": "²"}, {"max_qty": "²"}, {"sort": "²"}, {"sort": "9" * 40}):
        assert _item_form(c, **over).status_code == 302
    assert sql(app, "SELECT COUNT(*) c FROM items")[0]["c"] == 11 + 1          # เฉพาะ sort='²'/ยาวเกินที่เป็นค่า 0 ได้ (บันทึก 1 รายการ เพราะรหัสซ้ำ)


def test_max_or_min_above_cap_rejected(app):
    c = login(app, "admin")
    _item_form(c, max_qty="9999999")
    _item_form(c, code="EQ-97", min_qty="2000000", max_qty="3000000")
    assert sql(app, "SELECT 1 FROM items WHERE code IN ('EQ-98','EQ-97')") == []


def test_unicode_digit_ids_in_rfq_forms_do_not_500(app):
    stock(app)
    c = login(app, "storekeeper")
    c.post("/rfq/new", data={"_csrf": csrf(c)})
    rid = sql(app, "SELECT id FROM rfqs")[0]["id"]
    r = c.post(f"/rfq/{rid}/lines", data={"_csrf": csrf(c), "line_id": "²", "remove": "²", "add_item_id": "²"})
    assert r.status_code in (302, 200)
    c.post(f"/rfq/{rid}/send", data={"_csrf": csrf(c), "supplier": "A"})
    r = c.post(f"/rfq/{rid}/receive", data={"_csrf": csrf(c), "rcv_²": "1"})
    assert r.status_code in (302, 200)


def test_draft_form_first_submit_button_is_not_remove(app):
    stock(app)
    c = login(app, "storekeeper")
    c.post("/rfq/new", data={"_csrf": csrf(c)})
    rid = sql(app, "SELECT id FROM rfqs")[0]["id"]
    html = c.get(f"/rfq/{rid}").get_data(as_text=True)
    form = html[html.index(f'action="/rfq/{rid}/lines"'):]
    first = re.search(r"<button[^>]*>", form).group(0)
    assert 'name="remove"' not in first and "hidden" in first
