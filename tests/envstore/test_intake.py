import io
import json
from datetime import datetime

import pytest
from openpyxl import Workbook

from envstore import appsettings, cabinets, inspections, inspectors, intake
from envstore.db import connect
from tests.envstore.conftest import csrf
from tests.envstore.helpers import login, make_cabinet, sql

SECRET = "k"


@pytest.fixture
def db(app):
    con = connect(app.config["DATABASE"])
    yield con
    con.close()


def raw(db, cid, now=None, **over):
    """แถวจาก Forms/SharePoint ที่ถูกต้อง (ตู้ cid, ผู้ตรวจ EMP123, รหัส QR ของงวดปัจจุบัน)"""
    now = now or datetime.now()
    cab = db.execute("SELECT * FROM cabinets WHERE id=?", (cid,)).fetchone()
    r = {"EmployeeId": "EMP123", "FullName": "สมชาย ใจดี", "CabinetCode": cab["code"], "QrToken": cabinets.qr_token(SECRET, cab["code"], cabinets.period_of(now.date())),
         "Checks": "ป้ายบ่งชี้ชัดเจน;เบอร์โทรฉุกเฉินติดอยู่", "Note": "", "Created": now.strftime("%Y-%m-%d %H:%M:%S")}
    for s in cabinets.standard(db, cid):
        code = db.execute("SELECT code FROM items WHERE id=?", (s["item_id"],)).fetchone()[0].replace("-", "_")
        r[f"Cnt_{code}"] = str(s["required_qty"])
        if not s["consumable"]:
            r[f"Cond_{code}"] = "ปกติ"
    r.update(over)
    return r


@pytest.fixture
def setup(app, db):
    cid = make_cabinet(app)
    assert inspectors.upsert(db, "EMP123", "สมชาย ใจดี", "ผลิต 1") is None
    return cid


def go(db, r, ext="graph:1", now=None):
    ids = intake.ingest(db, [{"external_id": ext, "source": "graph", "raw": r}])
    return [intake.process_row(db, i, SECRET, now) for i in ids], ids


def status(db, rid):
    return db.execute("SELECT status, reason FROM intake_rows WHERE id=?", (rid,)).fetchone()


def test_valid_row_auto_accepted_creates_forms_inspection(db, setup):
    res, ids = go(db, raw(db, setup))
    assert res == ["accepted"]
    s = db.execute("SELECT * FROM inspections").fetchone()
    assert (s["source"], s["employee_id"], s["inspector_name"], s["status"]) == ("forms", "EMP123", "สมชาย ใจดี", "submitted")
    assert db.execute("SELECT inspection_id FROM intake_rows").fetchone()[0] == s["id"]
    assert db.execute("SELECT COUNT(*) FROM movements").fetchone()[0] == 0                 # ผลตรวจจาก Forms ไม่ตัดสต็อก


@pytest.mark.parametrize("over,why", [
    ({"EmployeeId": "NOPE99"}, "ไม่อยู่ในทะเบียน"),
    ({"QrToken": "wrongtoken00"}, "QR"),
    ({"QrToken": ""}, "QR"),
    ({"Created": "2025-01-05 09:00:00"}, "นอกงวด"),
    ({"Cnt_EQ_02": "99999"}, "ผิดปกติ"),
])
def test_rules_hold_row_for_review_with_reason(db, setup, over, why):
    res, ids = go(db, raw(db, setup, **over), now=datetime.now())
    st = status(db, ids[0])
    assert res == ["needs_review"] and why in st["reason"]
    assert db.execute("SELECT COUNT(*) FROM inspections").fetchone()[0] == 0


def test_inspector_of_other_unit_held(db, setup):
    inspectors.upsert(db, "EMP777", "คนอื่น", "ผลิต 2")
    res, ids = go(db, raw(db, setup, EmployeeId="EMP777"))
    assert res == ["needs_review"] and "หน่วยงาน" in status(db, ids[0])["reason"]


def test_inactive_inspector_held(db, setup):
    db.execute("UPDATE inspectors SET active=0")
    assert go(db, raw(db, setup))[0] == ["needs_review"]


@pytest.mark.parametrize("bad", ["abc", "-1", "1.5", "²", "", "1000001"])
def test_bad_counts_are_hard_failures_and_cannot_be_force_accepted(app, db, setup, bad):
    res, ids = go(db, raw(db, setup, Cnt_EQ_02=bad))
    assert res == ["needs_review"]
    adm = {"id": login(app, "admin").uid, "role": "admin", "unit": ""}
    errs = intake.decide_accept(db, ids[0], adm, "ยืนยันเอง", SECRET)
    assert errs and "ไม่ครบ" in errs[0] and db.execute("SELECT COUNT(*) FROM inspections").fetchone()[0] == 0


def test_unknown_cabinet_is_hard(db, setup):
    res, ids = go(db, raw(db, setup, CabinetCode="NOPE-1"))
    assert res == ["needs_review"] and "ไม่พบตู้" in status(db, ids[0])["reason"]


def test_duplicate_external_id_ignored(db, setup):
    r = raw(db, setup)
    go(db, r, "graph:7")
    assert intake.ingest(db, [{"external_id": "graph:7", "source": "graph", "raw": r}]) == []
    assert db.execute("SELECT COUNT(*) FROM intake_rows").fetchone()[0] == 1


def test_flood_from_one_employee_held(app, db, setup):
    cabs = [setup] + [make_cabinet(app, f"9-C{i}") for i in range(1, 8)]
    outs = []
    for i, cid in enumerate(cabs):
        outs += go(db, raw(db, cid), ext=f"graph:{i}")[0]
    assert outs[:5] == ["accepted"] * 5 and outs[5:] == ["needs_review"] * 3          # เกิน 5 แถวใน 10 นาทีจากรหัสเดียวถูกพัก


def test_flood_counts_submission_time_not_fetch_time(app, db, setup):
    """นำเข้าแบ็กล็อกที่ส่งห่างกันหลายชั่วโมง ไม่ถูกมองว่าส่งถี่"""
    cabs = [setup] + [make_cabinet(app, f"8-C{i}") for i in range(1, 7)]
    outs = []
    for i, cid in enumerate(cabs):
        t = datetime.now().replace(hour=1 + i, minute=0, second=0, microsecond=0)
        outs += go(db, raw(db, cid, Created=t.strftime("%Y-%m-%d %H:%M:%S")), ext=f"graph:{i}")[0]
    assert outs == ["accepted"] * 7


def test_confirmed_period_blocks_auto_accept(app, db, setup):
    go(db, raw(db, setup), "graph:1")
    iid = db.execute("SELECT id FROM inspections").fetchone()[0]
    inspections.confirm(db, iid, {"id": login(app, "admin").uid, "role": "admin", "unit": ""})
    res, ids = go(db, raw(db, setup), "graph:2")
    assert res == ["needs_review"] and "ยืนยัน" in status(db, ids[0])["reason"]


def test_resubmit_is_held_for_review_then_manual_accept_supersedes(app, db, setup):
    go(db, raw(db, setup), "graph:1")
    res, ids = go(db, raw(db, setup, Cnt_EQ_02="10"), "graph:2")
    assert res == ["needs_review"] and "ซ้ำงวด" in status(db, ids[0])["reason"]


def test_oversize_payload_rejected_not_processed(db, setup):
    r = raw(db, setup, Note="x" * 200_000)
    ids = intake.ingest(db, [{"external_id": "graph:big", "source": "graph", "raw": r}])
    row = db.execute("SELECT status, length(payload) AS n FROM intake_rows").fetchone()
    assert ids == [] and row["status"] == "rejected" and row["n"] <= 2000


def test_decide_accept_soft_failure_needs_reason_and_flags_audit(app, db, setup):
    res, ids = go(db, raw(db, setup, EmployeeId="NOPE99"))
    adm = {"id": login(app, "admin").uid, "role": "admin", "unit": ""}
    assert intake.decide_accept(db, ids[0], adm, " ", SECRET)
    assert intake.decide_accept(db, ids[0], adm, "ตรวจสอบกับหัวหน้าแล้ว", SECRET) == []
    assert status(db, ids[0])["status"] == "accepted" and db.execute("SELECT audit_flag FROM inspections").fetchone()[0] == 1
    assert intake.decide_accept(db, ids[0], adm, "ซ้ำ", SECRET)                      # ตัดสินแล้วตัดสินซ้ำไม่ได้


def test_decide_reject(app, db, setup):
    res, ids = go(db, raw(db, setup, EmployeeId="NOPE99"))
    adm = {"id": login(app, "admin").uid, "role": "admin", "unit": ""}
    assert intake.decide_reject(db, ids[0], adm, "") and intake.decide_reject(db, ids[0], adm, "ปลอม") == []
    assert status(db, ids[0])["status"] == "rejected" and intake.decide_reject(db, ids[0], adm, "อีกที")


def test_audit_sampling_follows_percentage(db, setup):
    appsettings.put(db, "audit_pct", "100")
    go(db, raw(db, setup))
    assert db.execute("SELECT audit_flag FROM inspections").fetchone()[0] == 1


def test_audit_done_records_event_once(app, db, setup):
    appsettings.put(db, "audit_pct", "100")
    go(db, raw(db, setup))
    iid = db.execute("SELECT id FROM inspections").fetchone()[0]
    u = {"id": login(app, "storekeeper").uid, "role": "storekeeper", "unit": ""}
    assert inspections.audit_done(db, iid, u, "") and inspections.audit_done(db, iid, u, "ตรงกับที่รายงาน") == []
    assert inspections.audit_done(db, iid, u, "อีกที") and db.execute("SELECT audit_flag FROM inspections").fetchone()[0] == 2


def test_thai_headers_normalize_like_english(db, setup):
    items = {i["name_th"].split(" ")[0]: i["id"] for i in db.execute("SELECT id, name_th FROM items")}
    n = intake.normalize(db, {"รหัสพนักงาน": "EMP123", "ชื่อ-นามสกุล": "ก", "ตู้ที่ตรวจ": "1-C2", "รหัสยืนยันจาก QR": "tok", "ผ้าถู (ผืน)": "50", "พลั่ว (ชิ้น)": "1", "สภาพ พลั่ว": "ชำรุด"})
    assert n["employee_id"] == "EMP123" and n["cabinet_code"] == "1-C2" and n["qr_token"] == "tok"
    assert n["counts"][items["ผ้าถู"]] == "50" and n["counts"][items["พลั่ว"]] == "1" and n["conditions"][items["พลั่ว"]] == "ชำรุด"


def test_script_in_note_is_escaped_on_pages(app, db, setup):
    go(db, raw(db, setup, Note="<script>alert(1)</script>"))
    iid = db.execute("SELECT id FROM inspections").fetchone()[0]
    c = login(app, "admin")
    assert "<script>alert(1)</script>" not in c.get(f"/inspections/{iid}").get_data(as_text=True)
    go(db, raw(db, setup, EmployeeId="X<b>1"), "graph:x")
    rid = db.execute("SELECT id FROM intake_rows ORDER BY id DESC").fetchone()[0]
    assert "<script>" not in c.get(f"/intake/{rid}").get_data(as_text=True)


# ---------------- ไฟล์ Excel / CSV ----------------
def _xlsx(rows):
    wb = Workbook()
    ws = wb.active
    for r in rows:
        ws.append(r)
    b = io.BytesIO()
    wb.save(b)
    return b.getvalue()


def test_excel_import_accepts_valid_and_dedupes_on_reupload(db, setup):
    r = raw(db, setup)
    data = _xlsx([list(r.keys()), list(r.values())])
    out, errs = intake.import_file(db, "forms.xlsx", data, SECRET)
    assert errs == [] and out == {"read": 1, "new": 1, "accepted": 1, "review": 0}
    out2, _ = intake.import_file(db, "forms.xlsx", data, SECRET)
    assert out2["new"] == 0 and db.execute("SELECT COUNT(*) FROM inspections").fetchone()[0] == 1


def test_csv_import_and_formula_text_is_just_text(db, setup):
    r = raw(db, setup, Note="=HYPERLINK(\"http://evil\")")
    head = ",".join(r.keys())
    body = ",".join('"' + str(v).replace('"', '""') + '"' for v in r.values())
    out, errs = intake.import_file(db, "forms.csv", (head + "\n" + body).encode("utf-8-sig"), SECRET)
    assert errs == [] and out["accepted"] == 1
    assert db.execute("SELECT note FROM inspections").fetchone()[0].startswith("=HYPERLINK")


@pytest.mark.parametrize("name,data", [("x.txt", b"a"), ("x.xlsx", b"not a zip"), ("x.csv", b"\xff\xfe\x00bad"), ("x.csv", b""), ("big.csv", b"a,b\n" + b"1,2\n" * 2_000_000)])
def test_bad_files_rejected_without_rows(db, setup, name, data):
    out, errs = intake.import_file(db, name, data, SECRET)
    assert errs and db.execute("SELECT COUNT(*) FROM intake_rows").fetchone()[0] == 0


def test_too_many_rows_rejected(db, setup):
    rows = [["EmployeeId"]] + [[f"E{i}"] for i in range(2500)]
    out, errs = intake.import_file(db, "many.xlsx", _xlsx(rows), SECRET)
    assert errs and db.execute("SELECT COUNT(*) FROM intake_rows").fetchone()[0] == 0


# ---------------- ทะเบียนผู้ตรวจ ----------------
def test_inspector_registry_validation_and_csv_all_or_nothing(db):
    assert inspectors.upsert(db, "ab", "x", "") and inspectors.upsert(db, "OK123", "", "")
    good = b"employee_id,name,unit\nA1001,\xe0\xb8\x81,U1\nA1002,\xe0\xb8\x82,U1\n"
    assert inspectors.import_csv(db, good) == (2, [])
    bad = b"employee_id,name,unit\nB1001,x,U\nbad id!,y,U\n"
    n, errs = inspectors.import_csv(db, bad)
    assert n == 0 and errs and inspectors.find(db, "B1001") is None
    assert inspectors.import_csv(db, b"foo,bar\n1,2\n")[1]


def test_sharepoint_export_headers_thai_created_and_title_do_not_clobber_fields(db, setup):
    r = raw(db, setup)
    r.pop("Created")
    r["ชื่อ"] = "RESP-1"                                   # หัวคอลัมน์ Title ของ SharePoint ไทย
    r["สร้างเมื่อ"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    n = intake.normalize(db, r)
    assert n["name"] == "สมชาย ใจดี" and n["submitted_at"]
    res, ids = go(db, r)
    assert res == ["accepted"]
