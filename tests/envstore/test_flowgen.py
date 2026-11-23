import json
import re

import pytest

from envstore import flowgen
from envstore.db import connect
from tests.envstore.helpers import login


@pytest.fixture
def db(app):
    con = connect(app.config["DATABASE"])
    yield con
    con.close()


def test_mapping_covers_every_item_and_condition_only_for_non_consumables(db):
    cols = [r["column"] for r in flowgen.mapping(db)]
    assert len(cols) == len(set(cols))
    for i in range(1, 12):
        assert f"Cnt_EQ_{i:02d}" in cols
    assert "Cond_EQ_01" in cols and "Cond_EQ_02" not in cols            # ผ้าถู (EQ-02) เป็นของสิ้นเปลือง
    assert {"EmployeeId", "CabinetCode", "QrToken", "Checks", "Note", "ResponseId"} <= set(cols)


def test_columns_match_what_the_intake_normalizer_understands(db):
    """ชื่อคอลัมน์ที่ flow เขียนต้องถูกอ่านกลับได้โดย intake.normalize (กันคู่มือกับโค้ดไม่ตรงกัน)"""
    from envstore import intake
    raw = {r["column"]: "1" for r in flowgen.mapping(db)}
    raw.update({"EmployeeId": "E1", "CabinetCode": "1-C2", "QrToken": "tok", "ResponseId": "R1", "Checks": "ป้ายบ่งชี้ชัดเจน;กล่องเอกสารครบ"})
    n = intake.normalize(db, raw)
    assert n["employee_id"] == "E1" and n["cabinet_code"] == "1-C2" and n["qr_token"] == "tok" and n["response_id"] == "R1"
    assert len(n["counts"]) == 11 and len(n["conditions"]) == 7
    assert intake._checks_keys(n["checks"]) == ["sign", "docs"]


def test_flow_definition_is_valid_json_with_expected_structure(db):
    d = json.loads(flowgen.definition_json(db))
    fd = d["properties"]["definition"]
    assert "When_a_new_response_is_submitted" in fd["triggers"]
    scope = fd["actions"]["Process_response"]["actions"]
    item = scope["Create_item"]["inputs"]["parameters"]["item"]
    assert item["Title"].startswith("@{triggerOutputs()") and "Cnt_EQ_11" in item and "Cond_EQ_01" in item and "ResponseId" in item
    assert set(fd["actions"]["Notify_IT_on_failure"]["runAfter"]["Process_response"]) == {"Failed", "TimedOut"}
    assert {"FormId", "SiteUrl", "ListName", "QuestionIds"} <= set(fd["parameters"])


def test_expressions_are_balanced_and_multi_choice_is_joined(db):
    for row in flowgen.mapping_csv_rows(db)[1:]:
        e = row[4]
        assert e.count("(") == e.count(")") and e.count("[") == e.count("]") and e.count("{") == e.count("}"), e
    checks = [r for r in flowgen.mapping_csv_rows(db) if r[2] == "Checks"][0][4]
    assert "join(json(" in checks and "';'" in checks


def test_no_secrets_or_real_ids_in_generated_files(db):
    text = flowgen.definition_json(db)
    assert "REPLACE" in text and not re.search(r"[0-9a-f]{8}-[0-9a-f]{4}-", text) and "secret" not in text.lower()


def test_download_routes_permissions_and_content(app):
    st, viewer = login(app, "storekeeper"), login(app, "viewer")
    for p, ctype in (("/intake/powerautomate-flow.json", "application/json"), ("/intake/powerautomate-mapping.csv", "text/csv")):
        r = st.get(p)
        assert r.status_code == 200 and r.mimetype == ctype and "attachment" in r.headers["Content-Disposition"]
        assert viewer.get(p).status_code == 403
    assert json.loads(st.get("/intake/powerautomate-flow.json").data)["properties"]["displayName"]


def test_cli_generates_files(tmp_path, monkeypatch):
    import subprocess, sys, os
    root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    env = dict(os.environ, ENV_DATABASE=str(tmp_path / "e.db"))
    r = subprocess.run([sys.executable, os.path.join(root, "tools", "make_powerautomate.py"), str(tmp_path / "out")], capture_output=True, text=True, env=env, cwd=root)
    assert r.returncode == 0, r.stderr
    assert (tmp_path / "out" / "powerautomate-mapping.csv").exists() and json.loads((tmp_path / "out" / "envstore-forms-to-sharepoint.flow.json").read_text(encoding="utf-8"))


def test_list_template_csv_header_is_column_names_with_title_first(db):
    import csv, io
    rows = list(csv.reader(io.StringIO(flowgen.list_template_csv(db))))
    head, sample = rows[0], rows[1]
    assert head[0] == "Title" and {"EmployeeId", "Cnt_EQ_01", "Cond_EQ_01", "Checks", "Note", "ResponseId"} <= set(head)
    assert len(head) == len(set(head)) == len(sample) and all(re.fullmatch(r"[A-Za-z0-9_]+", h) for h in head)


def test_list_template_route(app):
    r = login(app, "storekeeper").get("/intake/sharepoint-list-template.csv")
    assert r.status_code == 200 and r.get_data(as_text=True).lstrip("﻿").startswith("Title,EmployeeId")
    assert login(app, "viewer").get("/intake/sharepoint-list-template.csv").status_code == 403
