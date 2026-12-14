import os
import time

import pytest

from envstore import intake
from envstore.db import connect
from tests.envstore.helpers import make_cabinet, login as _login
from tests.envstore.test_intake import SECRET, _xlsx, raw
from envstore import inspectors


@pytest.fixture
def db(app):
    con = connect(app.config["DATABASE"])
    yield con
    con.close()


@pytest.fixture
def cid(app, db):
    c = make_cabinet(app)
    assert inspectors.upsert(db, "EMP123", "สมชาย ใจดี", "ผลิต 1") is None
    return c


def _put(folder, name, data, age=120):
    p = folder / name
    p.write_bytes(data)
    t = time.time() - age
    os.utime(p, (t, t))
    return p


def _file(db, cid):
    r = raw(db, cid)
    return _xlsx([list(r.keys()), list(r.values())])


def test_folder_imports_new_file_once(db, cid, tmp_path):
    _put(tmp_path, "Forms.xlsx", _file(db, cid))
    out = intake.import_folder(db, str(tmp_path), SECRET)
    assert out["files"] == 1 and out["accepted"] == 1 and out["errors"] == []
    out2 = intake.import_folder(db, str(tmp_path), SECRET)                 # ไฟล์ไม่เปลี่ยน → ไม่อ่านซ้ำ
    assert out2["files"] == 0
    assert db.execute("SELECT COUNT(*) FROM inspections").fetchone()[0] == 1


def test_changed_file_is_reread_but_rows_not_duplicated(db, cid, tmp_path):
    p = _put(tmp_path, "Forms.xlsx", _file(db, cid))
    intake.import_folder(db, str(tmp_path), SECRET)
    r1, r2 = raw(db, cid), raw(db, cid, EmployeeId="EMP999")
    data = _xlsx([list(r1.keys()), list(r1.values()), list(r2.values())])
    _put(tmp_path, "Forms.xlsx", data)
    out = intake.import_folder(db, str(tmp_path), SECRET)
    assert out["files"] == 1 and db.execute("SELECT COUNT(*) FROM intake_rows").fetchone()[0] == 2     # แถวแรกซ้ำไม่เพิ่ม


def test_file_still_being_written_is_skipped(db, cid, tmp_path):
    _put(tmp_path, "Forms.xlsx", _file(db, cid), age=2)                   # แก้ไขเมื่อ 2 วินาทีก่อน = ยังซิงก์อยู่
    out = intake.import_folder(db, str(tmp_path), SECRET)
    assert out["files"] == 0 and db.execute("SELECT COUNT(*) FROM intake_rows").fetchone()[0] == 0


def test_ignores_temp_hidden_and_other_types_and_subfolders(db, cid, tmp_path):
    d = _file(db, cid)
    _put(tmp_path, "~$Forms.xlsx", d)
    _put(tmp_path, ".hidden.xlsx", d)
    _put(tmp_path, "notes.txt", b"x")
    (tmp_path / "sub").mkdir()
    _put(tmp_path / "sub", "Forms.xlsx", d)
    assert intake.import_folder(db, str(tmp_path), SECRET)["files"] == 0


def test_bad_file_reports_error_and_does_not_block_others(db, cid, tmp_path):
    _put(tmp_path, "a_bad.xlsx", b"not an excel")
    _put(tmp_path, "b_good.xlsx", _file(db, cid))
    out = intake.import_folder(db, str(tmp_path), SECRET)
    assert out["files"] == 1 and len(out["errors"]) == 1 and "a_bad.xlsx" in out["errors"][0]
    assert intake.import_folder(db, str(tmp_path), SECRET)["errors"] == []     # ไฟล์เสียไม่ถูกอ่านซ้ำทุกรอบถ้าไม่เปลี่ยน


def test_missing_or_unset_folder_is_noop(db, tmp_path):
    assert intake.import_folder(db, "", SECRET) is None
    out = intake.import_folder(db, str(tmp_path / "nope"), SECRET)
    assert out["files"] == 0 and out["errors"]


def test_big_file_is_rejected_before_reading(db, cid, tmp_path):
    _put(tmp_path, "huge.csv", b"a" * (intake.MAX_FILE + 1))
    out = intake.import_folder(db, str(tmp_path), SECRET)
    assert out["files"] == 0 and out["errors"]


def test_forms_style_sample_workbook_is_accepted_end_to_end(db, cid, tmp_path):
    from envstore import formsample
    code = db.execute("SELECT code FROM cabinets WHERE id=?", (cid,)).fetchone()[0]
    _put(tmp_path, "Inspection.xlsx", formsample.build(db, code, SECRET))
    out = intake.import_folder(db, str(tmp_path), SECRET)
    assert out["errors"] == [] and out["accepted"] == 1 and out["review"] == 0
    s = db.execute("SELECT employee_id, source FROM inspections").fetchone()
    assert (s["employee_id"], s["source"]) == ("EMP123", "forms")


def test_sample_unknown_cabinet_raises(db):
    from envstore import formsample
    with pytest.raises(ValueError):
        formsample.build(db, "NOPE", SECRET)


def test_sample_accepted_when_cabinet_qr_rotated(db, cid, tmp_path):
    from envstore import formsample
    db.execute("UPDATE cabinets SET qr_epoch=3 WHERE id=?", (cid,))
    code = db.execute("SELECT code FROM cabinets WHERE id=?", (cid,)).fetchone()[0]
    _put(tmp_path, "S.xlsx", formsample.build(db, code, SECRET))
    assert intake.import_folder(db, str(tmp_path), SECRET)["accepted"] == 1


def test_resolve_secret_falls_back_to_sso_like_the_app(monkeypatch):
    from envstore.app import create_app, resolve_secret
    monkeypatch.delenv("ENV_SECRET_KEY", raising=False)
    monkeypatch.setenv("SSO_SECRET", "x" * 40)
    assert create_app({"TESTING": True, "DATABASE": ":memory:"}).config["SECRET_KEY"] == resolve_secret()
    monkeypatch.delenv("SSO_SECRET")
    with pytest.raises(RuntimeError):
        resolve_secret()


def test_forms_question_list_matches_headers_the_importer_understands(db, cid, tmp_path):
    import importlib.util, os as _os
    spec = importlib.util.spec_from_file_location("fq", _os.path.join(_os.path.dirname(__file__), "..", "..", "tools", "forms_questions.py"))
    fq = importlib.util.module_from_spec(spec); spec.loader.exec_module(fq)
    txt = fq.build(db)
    for r in db.execute("SELECT name_th, unit, consumable FROM items WHERE active=1"):
        assert f"{r['name_th']} ({r['unit']})" in txt
        assert (f"สภาพ{r['name_th']}" in txt) == (not r["consumable"])
    assert "รหัสพนักงาน" in txt and "รหัสยืนยันจาก QR" in txt and "องค์ประกอบมาตรฐาน" in txt


def test_qr_permanent_mode_default_survives_month_change_and_rotation(db, cid):
    from datetime import date
    from envstore import cabinets
    cab = db.execute("SELECT * FROM cabinets WHERE id=?", (cid,)).fetchone()
    t = cabinets.current_token(db, SECRET, cab)
    assert cabinets.token_valid(db, SECRET, cab, t, date(2030, 6, 1))                   # ผ่านไปหลายปีก็ยังใช้ได้
    assert not cabinets.token_valid(db, SECRET, cab, "x" * 12, date.today())
    old_monthly = cabinets.qr_token(SECRET, cab["code"], cabinets.period_of(date.today()), cab["qr_epoch"])
    assert cabinets.token_valid(db, SECRET, cab, old_monthly, date.today())             # QR รายเดือนที่พิมพ์ไปแล้วยังใช้ได้
    db.execute("UPDATE cabinets SET qr_epoch=qr_epoch+1 WHERE id=?", (cid,))
    cab2 = db.execute("SELECT * FROM cabinets WHERE id=?", (cid,)).fetchone()
    assert not cabinets.token_valid(db, SECRET, cab2, t, date.today())                  # เปลี่ยนรหัสตู้ → ถาวรเดิมใช้ไม่ได้


def test_qr_monthly_mode_rejects_permanent_token(db, cid):
    from datetime import date
    from envstore import appsettings, cabinets
    cab = db.execute("SELECT * FROM cabinets WHERE id=?", (cid,)).fetchone()
    perm = cabinets.current_token(db, SECRET, cab)
    appsettings.put(db, "qr_mode", "monthly")
    assert not cabinets.token_valid(db, SECRET, cab, perm, date.today())
    assert cabinets.token_valid(db, SECRET, cab, cabinets.current_token(db, SECRET, cab), date.today())


def test_settings_page_saves_qr_mode(app, db):
    from tests.envstore.conftest import csrf
    c = _login(app, "admin")
    r = c.post("/admin/settings", data={"_csrf": csrf(c), "inspection_due_day": "5", "count_due_day": "25", "qr_mode": "monthly"})
    assert r.status_code in (200, 302)
    from envstore import appsettings
    assert appsettings.get(connect(app.config["DATABASE"]), "qr_mode") == "monthly"


def test_checks_accept_json_array_from_power_automate(db):
    assert intake._checks_keys('["ป้ายบ่งชี้ชัดเจน","เบอร์โทรฉุกเฉินติดอยู่"]') == ["sign", "phone"]
    assert intake._checks_keys("ป้ายบ่งชี้ชัดเจน;เบอร์โทรฉุกเฉินติดอยู่") == ["sign", "phone"]
    assert intake._checks_keys("[ไม่ใช่ json") == []


def test_flow_workbook_has_table_and_headers_importer_understands(db, cid, tmp_path):
    import io
    from openpyxl import load_workbook
    from envstore import formsample
    wb = load_workbook(io.BytesIO(formsample.workbook_template(db)))
    ws = wb["Responses"]
    assert "Responses" in ws.tables
    heads = [c.value for c in ws[1]]
    assert heads[:6] == ["ResponseId", "Completion time", "รหัสพนักงาน", "ชื่อ-นามสกุล", "ตู้ที่ตรวจ", "รหัสยืนยันจาก QR"]
    for r in db.execute("SELECT name_th, unit FROM items WHERE active=1"):
        assert f"{r['name_th']} ({r['unit']})" in heads
    # แถวเปล่าในตารางต้องไม่ถูกนำเข้า
    _put(tmp_path, "t.xlsx", formsample.workbook_template(db))
    out = intake.import_folder(db, str(tmp_path), SECRET)
    assert out["errors"] == [] and out["new"] == 0


def test_thai_forms_workbook_headers_give_submission_time(db, cid, tmp_path):
    """ไฟล์ Excel ของ Forms ภาษาไทย: «เวลาที่เสร็จสมบูรณ์» (เซลล์วันเวลา) ต้องถูกอ่านเป็นเวลาส่ง ไม่ถูกพักเรื่อง «ไม่พบเวลาส่ง»"""
    from datetime import datetime, timedelta
    from envstore import formsample
    code = db.execute("SELECT code FROM cabinets WHERE id=?", (cid,)).fetchone()[0]
    import io
    from openpyxl import load_workbook
    wb = load_workbook(io.BytesIO(formsample.build(db, code, SECRET)))
    ws = wb.active
    heads = [c.value for c in ws[1]]
    row = [c.value for c in ws[2]]
    heads[heads.index("Completion time")] = "เวลาที่เสร็จสมบูรณ์"
    heads[heads.index("Start time")] = "เวลาเริ่มต้น"
    heads[heads.index("Email")] = "อีเมล"
    for i, h in enumerate(heads):
        ws.cell(1, i + 1).value = h
    ws.cell(2, heads.index("เวลาที่เสร็จสมบูรณ์") + 1).value = datetime.now() - timedelta(minutes=2)
    buf = io.BytesIO(); wb.save(buf)
    _put(tmp_path, "th.xlsx", buf.getvalue())
    out = intake.import_folder(db, str(tmp_path), SECRET)
    assert out["accepted"] == 1 and out["review"] == 0


def test_posix_tz_for_windows_runtime():
    from shared.timezone import posix_tz
    assert posix_tz("Asia/Bangkok") == "ICT-7"
    assert posix_tz("Asia/Kolkata") == "ICT-5:30"
    assert posix_tz("UTC") == "ICT-0"
    assert posix_tz("America/Sao_Paulo") == "ICT+3"


def test_qr_sheets_scale_svg_to_card(app, db, cid):
    c = _login(app, "admin")
    for url in ("/admin/cabinets/qr-sheet", f"/admin/cabinets/{cid}/qr"):
        html = c.get(url).get_data(as_text=True)
        assert 'class="qrbox"' in html and ".qrbox svg{display:block;width:100%;height:auto}" in html


def test_issue_form_recipient_must_come_from_database(app, db, cid):
    from envstore import inspectors as _ins
    from tests.envstore.conftest import csrf
    from tests.envstore.helpers import stock
    ids = stock(app, {"ผ้าถู": 50})
    iid = ids["ผ้าถู"]
    c = _login(app, "admin")
    html = c.get("/store/issue").get_data(as_text=True)
    assert 'name="unit"' in html and 'name="employee_id"' in html and "EMP123" in html and "ผลิต 1" in html
    base = {"_csrf": csrf(c), "item_id": iid, "qty": "5"}
    c.post("/store/issue", data={**base, "unit": "หน่วยที่ไม่มี"})
    assert db.execute("SELECT COUNT(*) FROM movements WHERE kind='issue'").fetchone()[0] == 0
    c.post("/store/issue", data={**base})                                       # ไม่เลือกหน่วยงาน
    assert db.execute("SELECT COUNT(*) FROM movements WHERE kind='issue'").fetchone()[0] == 0
    _ins.upsert(db, "EMP777", "คนอื่น", "ผลิต 2")
    c.post("/store/issue", data={**base, "unit": "ผลิต 1", "employee_id": "EMP777"})   # คนละหน่วย
    c.post("/store/issue", data={**base, "unit": "ผลิต 1", "employee_id": "NOBODY"})
    assert db.execute("SELECT COUNT(*) FROM movements WHERE kind='issue'").fetchone()[0] == 0
    c.post("/store/issue", data={**base, "unit": "ผลิต 1", "employee_id": "EMP123"})
    row = db.execute("SELECT reason FROM movements WHERE kind='issue'").fetchone()
    assert row and "ผลิต 1" in row[0] and "EMP123" in row[0]
    c.post("/store/issue", data={**base, "unit": "ผลิต 1"})                      # หน่วยงานอย่างเดียวได้
    assert db.execute("SELECT COUNT(*) FROM movements WHERE kind='issue'").fetchone()[0] == 2
