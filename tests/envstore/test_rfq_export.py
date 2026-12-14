import io

import pytest
from openpyxl import load_workbook

from envstore import rfq, rfq_export
from envstore.db import connect
from tests.envstore.conftest import csrf
from tests.envstore.helpers import login, sql, stock


@pytest.fixture
def db(app):
    con = connect(app.config["DATABASE"])
    yield con
    con.close()


@pytest.mark.parametrize("text", ["=SUM(A1)", "+1", "-1", "@x"])
def test_formula_like_text_is_stored_as_string_without_visible_apostrophe(text):
    from openpyxl import Workbook
    ws = Workbook().active
    c = rfq_export.put_text(ws, 1, 1, text)
    assert c.data_type == "s" and c.value == text


def test_safe_cell_thai_unchanged():
    assert rfq_export.safe_cell("ผ้าถู ดูดซับ") == "ผ้าถู ดูดซับ"


def test_xlsx_contains_lines_and_no_price_column(app, db):
    stock(app)
    rid = rfq.create_from_suggestions(db, user_id=None)
    ws = load_workbook(io.BytesIO(rfq_export.to_xlsx(db, rid))).active
    rows = [[c.value for c in r] for r in ws.iter_rows(min_row=6)]
    assert rows[0][:2] == ["ลำดับ", "รายการ"] and len(rows) == 6
    assert "ราคา" not in " ".join(str(v) for v in rows[0])


def test_xlsx_formula_injection_in_brand_field_is_text(app, db):
    stock(app)
    rid = rfq.create_from_suggestions(db, user_id=None)
    line = rfq.lines(db, rid)[0]["id"]
    rfq.update_lines(db, rid, [{"line_id": line, "qty": "3", "brand_wanted": "=HYPERLINK(\"http://x\")"}])
    ws = load_workbook(io.BytesIO(rfq_export.to_xlsx(db, rid))).active
    cell = ws.cell(row=7, column=4)
    assert cell.data_type == "s" and cell.value.startswith("=")


def test_export_and_print_routes(app, db):
    stock(app)
    rid = rfq.create_from_suggestions(db, user_id=None)
    c = login(app, "viewer")
    r = c.get(f"/rfq/{rid}/export.xlsx")
    assert r.status_code == 200 and "RFQ-" in r.headers["Content-Disposition"]
    html = c.get(f"/rfq/{rid}/print").get_data(as_text=True)
    assert 'class="sidebar"' not in html and "ผ้าถู" in html
