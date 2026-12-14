from datetime import date

import pytest

from envstore import cabinets, inspections, requisitions
from envstore.db import connect
from tests.envstore.conftest import csrf
from tests.envstore.helpers import full_counts, login, make_cabinet, sql, stock


@pytest.fixture
def db(app):
    con = connect(app.config["DATABASE"])
    yield con
    con.close()


def _short(app, db, cid):
    counts, conds = full_counts(app, cid, {"ผ้าถู": 10})
    return inspections.submit(db, cid, None, counts, conds, [], "")[0]


def test_resubmit_after_request_button_cancels_old_requisition(app, db):
    cid = make_cabinet(app)
    i1 = _short(app, db, cid)
    r1 = requisitions.ensure_for_inspection(db, i1, None)
    i2 = _short(app, db, cid)
    assert requisitions.get(db, r1)["status"] == "cancelled"
    inspections.confirm(db, i2, {"id": None, "role": "admin", "unit": ""})
    live = db.execute("SELECT COUNT(*) FROM requisitions WHERE status<>'cancelled'").fetchone()[0]
    assert live == 1


def test_resubmit_refused_when_requisition_already_issued(app, db):
    cid = make_cabinet(app)
    stock(app, {"ผ้าถู": 100})
    i1 = _short(app, db, cid)
    r1 = requisitions.ensure_for_inspection(db, i1, None)
    line = requisitions.lines(db, r1)[0]["id"]
    assert requisitions.issue(db, r1, {line: "5"}, user_id=None) == []
    counts, conds = full_counts(app, cid)
    iid, errs = inspections.submit(db, cid, None, counts, conds, [], "")
    assert iid == 0 and errs and db.execute("SELECT status FROM inspections WHERE id=?", (i1,)).fetchone()[0] == "submitted"


def test_non_ascii_token_is_refused_not_500(app):
    make_cabinet(app)
    c = login(app, "inspector")
    assert c.get("/inspect/1-C2?t=%E0%B8%81").status_code == 403
    assert not cabinets.token_ok("s", "1-C2", "ก", date.today())


def test_cabinet_edit_with_blank_name_changes_nothing(app, db):
    cid = make_cabinet(app)
    c = login(app, "admin")
    before = [(r["item_id"], r["required_qty"]) for r in cabinets.standard(db, cid)]
    first = before[0][0]
    c.post(f"/admin/cabinets/{cid}", data={"_csrf": csrf(c), "name_th": "   ", "plant": "x", f"req_{first}": "9"})
    assert [(r["item_id"], r["required_qty"]) for r in cabinets.standard(db, cid)] == before


def test_cabinet_requires_unit(app, db):
    assert cabinets.create(db, "U-1", "x", "p", "  ")[1]


def test_user_save_without_unit_field_keeps_unit(app):
    c = login(app, "admin")
    other = login(app, "supervisor", unit="ผลิต 1")
    c.post(f"/admin/users/{other.uid}", data={"_csrf": csrf(c), "role": "supervisor", "active": "1"})
    assert sql(app, "SELECT unit FROM users WHERE id=?", (other.uid,))[0]["unit"] == "ผลิต 1"


def test_supervisor_cannot_confirm_own_inspection(app, db):
    cid = make_cabinet(app)
    sv = login(app, "supervisor", unit="ผลิต 1")
    counts, conds = full_counts(app, cid)
    iid, _ = inspections.submit(db, cid, sv.uid, counts, conds, [], "")
    errs = inspections.confirm(db, iid, {"id": sv.uid, "role": "supervisor", "unit": "ผลิต 1"})
    assert errs and db.execute("SELECT status FROM inspections WHERE id=?", (iid,)).fetchone()[0] == "submitted"


def test_matrix_excel_headers_are_safe(app, db):
    import io
    from openpyxl import load_workbook
    from envstore import cabdash
    m = {"items": [{"id": 1, "name": "=HYPERLINK(1)"}], "rows": []}
    ws = load_workbook(io.BytesIO(cabdash.matrix_xlsx(m))).active
    assert ws.cell(row=1, column=4).data_type == "s" and ws.cell(row=1, column=4).value == "=HYPERLINK(1)"
