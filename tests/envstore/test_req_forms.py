"""ฟอร์มที่ 2 (Microsoft Forms): ยืนยันรับของ / เติมของที่ตู้ โดยผู้ตรวจที่ไม่มีบัญชีระบบ → ตารางพัก → ใบเบิก"""
import io

import pytest
from openpyxl import Workbook

from envstore import appsettings, inspectors, intake, requisitions
from tests.envstore.helpers import login
from tests.envstore.test_workflow_v2 import PICKUP, _qty, _setup, db  # noqa: F401

SECRET = "k"


def _row(db, rid, **over):
    r = requisitions.get(db, rid)
    base = {"รหัสพนักงาน": "EMP123", "ชื่อ-นามสกุล": "สมชาย ใจดี", "เลขที่ใบเบิก": r["number"],
            "รหัสยืนยันใบเบิก": requisitions.slip_token(SECRET, rid, r["number"]), "การดำเนินการ": "รับของแล้ว"}
    base.update(over)
    return base


def _ingest(db, raw, ext="x:1"):
    ids = intake.ingest(db, [{"external_id": ext, "source": "excel", "raw": raw}])
    return intake.process_row(db, ids[0], SECRET), ids[0]


@pytest.fixture
def issued(app, db):
    c = _setup(app, db)
    inspectors.upsert(db, "EMP123", "สมชาย ใจดี", "ผลิต 1")
    lines = _qty(db, c["rid"])
    assert requisitions.prepare(db, c["rid"], {lines["ผ้าถู"]: "12", lines["ถุงมือยาง"]: "3"}, PICKUP, user_id=c["store"]) == []
    return c


def test_receive_then_refill_via_forms_without_login(db, issued):
    res, rid_row = _ingest(db, _row(db, issued["rid"]), "x:1")
    assert res == "accepted"
    r = requisitions.get(db, issued["rid"])
    assert r["received_at"] and "EMP123" in r["received_emp"] and r["status"] == "issued"
    res2, _ = _ingest(db, _row(db, issued["rid"], **{"การดำเนินการ": "เติมของที่ตู้แล้ว"}), "x:2")
    assert res2 == "accepted"
    r = requisitions.get(db, issued["rid"])
    assert r["status"] == "confirmed" and "EMP123" in r["confirmed_emp"]
    row = db.execute("SELECT status, requisition_id, cabinet_code FROM intake_rows WHERE external_id='x:1'").fetchone()
    assert row["requisition_id"] == issued["rid"] and row["cabinet_code"]


@pytest.mark.parametrize("over, why", [({"รหัสยืนยันใบเบิก": "deadbeefdeadbeef"}, "รหัสยืนยันใบเบิก"), ({"รหัสพนักงาน": "NOPE"}, "ทะเบียน")])
def test_bad_token_or_unknown_employee_held_and_nothing_changes(db, issued, over, why):
    res, rid_row = _ingest(db, _row(db, issued["rid"], **over))
    assert res == "needs_review" and why in db.execute("SELECT reason FROM intake_rows WHERE id=?", (rid_row,)).fetchone()[0]
    assert requisitions.get(db, issued["rid"])["received_at"] is None


def test_other_unit_employee_is_held(db, issued):
    inspectors.upsert(db, "EMP999", "คนอื่น", "ผลิต 2")
    res, _ = _ingest(db, _row(db, issued["rid"], **{"รหัสพนักงาน": "EMP999"}))
    assert res == "needs_review"


def test_unknown_requisition_or_bad_action_is_hard(db, issued):
    res, _ = _ingest(db, _row(db, issued["rid"], **{"เลขที่ใบเบิก": "RQ-9999-9999"}), "x:1")
    assert res == "needs_review"
    res, rid_row = _ingest(db, _row(db, issued["rid"], **{"การดำเนินการ": "อื่นๆ"}), "x:2")
    assert res == "needs_review"
    assert intake.decide_accept(db, rid_row, {"id": None}, "ทดสอบ", SECRET)          # ข้อมูลไม่ครบ ยอมรับด้วยมือไม่ได้


def test_double_receive_is_held_and_manual_accept_applies_once(app, db, issued):
    assert _ingest(db, _row(db, issued["rid"]), "x:1")[0] == "accepted"
    res, rid_row = _ingest(db, _row(db, issued["rid"], **{"ชื่อ-นามสกุล": "ซ้ำ"}), "x:2")
    assert res == "needs_review"
    adm = {"id": login(app, "admin").uid}
    assert intake.decide_accept(db, rid_row, adm, "ทดสอบ", SECRET)                 # รับไปแล้ว → ปฏิเสธที่จะรับซ้ำ


def test_refill_before_prepare_is_held(app, db):
    c = _setup(app, db)
    inspectors.upsert(db, "EMP123", "สมชาย ใจดี", "ผลิต 1")
    res, _ = _ingest(db, _row(db, c["rid"], **{"การดำเนินการ": "เติมของที่ตู้แล้ว"}))
    assert res == "needs_review"                                                   # ยังไม่ได้จ่ายของ → ไม่ผ่าน
    assert requisitions.get(db, c["rid"])["status"] == "open"


def test_excel_file_route_handles_both_form_types(db, issued):
    r = _row(db, issued["rid"])
    wb = Workbook(); ws = wb.active
    ws.append(["Id", "เวลาที่เสร็จสมบูรณ์", *r.keys()]); ws.append([1, None, *r.values()])
    b = io.BytesIO(); wb.save(b)
    out, errs = intake.import_file(db, "f2.xlsx", b.getvalue(), SECRET)
    assert errs == [] and out["accepted"] == 1


def test_settings_validate_forms2_link_and_slip_shows_second_qr(app, db, issued):
    from tests.envstore.conftest import csrf
    c = login(app, "admin")
    good = "https://forms.cloud.microsoft/Pages/ResponsePage.aspx?id=abc&r1={REQ}&r2={TOKEN}"
    c.post("/admin/settings", data={"_csrf": csrf(c), "inspection_due_day": "5", "count_due_day": "25", "forms_req_prefill_url": "https://evil.test/{REQ}{TOKEN}"})
    assert appsettings.get(db, "forms_req_prefill_url") == ""
    c.post("/admin/settings", data={"_csrf": csrf(c), "inspection_due_day": "5", "count_due_day": "25", "forms_req_prefill_url": good})
    assert appsettings.get(db, "forms_req_prefill_url") == good
    r = requisitions.get(db, issued["rid"])
    tok = requisitions.slip_token(c.application.config["SECRET_KEY"], r["id"], r["number"])
    html = c.get(f"/slip/{r['id']}?t={tok}").get_data(as_text=True)
    assert "ยืนยันผ่าน Forms" in html and html.count("<svg") == 2


def test_status_label_shows_received_waiting_refill_and_who(app, db, issued):
    c = login(app, "admin")
    assert "รอรับ-เติม" in c.get(f"/requisitions/{issued['rid']}").get_data(as_text=True)
    assert _ingest(db, _row(db, issued["rid"]))[0] == "accepted"
    html = c.get(f"/requisitions/{issued['rid']}").get_data(as_text=True)
    assert "รับของแล้ว รอเติมที่ตู้" in html and "EMP123" in html and "รอรับ-เติม" not in html
    assert "รับของแล้ว รอเติมที่ตู้" in c.get("/requisitions").get_data(as_text=True)
