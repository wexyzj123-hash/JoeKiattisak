import io
from datetime import date

import pytest
from openpyxl import load_workbook

from envstore import cabdash, cabinets, inspections, rfq
from envstore.db import connect
from tests.envstore.helpers import full_counts, login, make_cabinet, stock


@pytest.fixture
def db(app):
    con = connect(app.config["DATABASE"])
    yield con
    con.close()


def _submit(app, db, cid, ov=None, conds=None):
    counts, cs = full_counts(app, cid, ov)
    cs.update(conds or {})
    return inspections.submit(db, cid, None, counts, cs, [], "")[0]


def test_matrix_cells_for_ok_short_damaged_none(app, db):
    a, b, c = make_cabinet(app, "1-C1"), make_cabinet(app, "1-C2"), make_cabinet(app, "1-C3")
    _submit(app, db, a)
    shovel = db.execute("SELECT id FROM items WHERE name_th LIKE 'พลั่ว%'").fetchone()[0]
    _submit(app, db, b, {"ผ้าถู": 38}, {shovel: "damaged"})
    m = cabdash.matrix(db, cabinets.period_of(date.today()), today=date.today())
    rows = {r["cab"]["code"]: r for r in m["rows"]}
    assert rows["1-C1"]["status"] == "ครบ" and rows["1-C2"]["status"] == "ขาด 1 รายการ"
    cloth = next(i["id"] for i in m["items"] if i["name"] == "ผ้าถู")
    assert rows["1-C2"]["cells"][cloth] == {"counted": 38, "required": 50, "state": "short"}
    assert rows["1-C2"]["cells"][shovel]["state"] == "damaged" and rows["1-C3"]["status"] in ("ยังไม่ส่ง", "เกินกำหนด")


def test_overdue_flag_only_after_due_day_in_current_period(app, db):
    make_cabinet(app)
    p = cabinets.period_of(date(2026, 11, 3))
    assert cabdash.matrix(db, p, today=date(2026, 11, 3))["rows"][0]["status"] == "ยังไม่ส่ง"
    assert cabdash.matrix(db, p, today=date(2026, 11, 9))["rows"][0]["status"] == "เกินกำหนด"
    assert cabdash.matrix(db, "2026-10", today=date(2026, 11, 9))["rows"][0]["status"] == "ยังไม่ส่ง"


def test_plant_filter(app, db):
    make_cabinet(app, "1-C1")
    cid = make_cabinet(app, "2-C1")
    db.execute("UPDATE cabinets SET plant='โรงงาน 2' WHERE id=?", (cid,))
    m = cabdash.matrix(db, cabinets.period_of(date.today()), "โรงงาน 2")
    assert [r["cab"]["code"] for r in m["rows"]] == ["2-C1"]


def test_control_list_counts_inspections_and_orders(app, db):
    cid = make_cabinet(app)
    _submit(app, db, cid)
    stock(app)
    rfq.create_from_suggestions(db, user_id=None)
    fy = cabdash.fiscal_year_of(date.today())
    rows = {r["item"]["name_th"].split(" ")[0]: r for r in cabdash.control_list(db, fy)}
    p = cabinets.period_of(date.today())
    cell = next(c for c in rows["ผ้าถู"]["cells"] if c["period"] == p)
    assert cell["inspected"] == 1 and cell["ordered"] == 1
    assert next(c for c in rows["พลั่ว"]["cells"] if c["period"] == p)["ordered"] == 0
    assert cabdash.fiscal_year_of(date(2027, 2, 1)) == 2026 and cabdash.fiscal_year_of(date(2026, 4, 1)) == 2026


def test_excel_exports_and_pages(app, db):
    cid = make_cabinet(app)
    _submit(app, db, cid)
    c = login(app, "viewer")
    ws = load_workbook(io.BytesIO(c.get("/cabinets/export.xlsx").data)).active
    assert ws["A2"].value == "1-C2"
    assert c.get("/control-list.xlsx?fy=2026").status_code == 200
    assert "Control List" in c.get("/control-list?fy=abc").get_data(as_text=True)
    html = c.get("/cabinets?period=bad&plant=%3Cb%3E").get_data(as_text=True)
    assert "&lt;b&gt;" in html or "<b>" not in html


def test_home_shows_cabinet_kpis(app, db):
    cid = make_cabinet(app)
    assert "ยังไม่มีตู้" not in login(app, "admin").get("/").get_data(as_text=True)
