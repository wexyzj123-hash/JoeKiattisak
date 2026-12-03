import os
import time

import pytest

from envstore import intake
from envstore.db import connect
from tests.envstore.helpers import make_cabinet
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
