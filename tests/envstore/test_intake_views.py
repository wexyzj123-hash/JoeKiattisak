import io

import pytest

from envstore import cabinets, inspectors, intake
from envstore.db import connect
from tests.envstore.conftest import csrf
from tests.envstore.helpers import login, make_cabinet, sql
from tests.envstore.test_intake import raw


@pytest.fixture
def db(app):
    con = connect(app.config["DATABASE"])
    yield con
    con.close()


def test_permissions_matrix(app):
    paths = ["/intake", "/admin/inspectors", "/intake/sharepoint-columns.csv"]
    for role, ok in (("viewer", False), ("inspector", False), ("supervisor", False), ("storekeeper", True), ("admin", True)):
        c = login(app, role)
        for p in paths:
            assert (c.get(p).status_code == 200) is ok, (role, p)
    assert login(app, "storekeeper").get("/admin/m365").status_code == 403
    assert login(app, "admin").get("/admin/m365").status_code == 200
    assert app.test_client().get("/intake").status_code == 302


def test_upload_and_decide_flow_via_web(app, db):
    cid = make_cabinet(app)
    inspectors.upsert(db, "EMP123", "สมชาย", "ผลิต 1")
    r = raw(db, cid, EmployeeId="NOPE99")
    csv_text = ",".join(r) + "\n" + ",".join(str(v) for v in r.values()) + "\n"
    c = login(app, "storekeeper")
    resp = c.post("/intake/upload", data={"_csrf": csrf(c), "file": (io.BytesIO(csv_text.encode("utf-8")), "f.csv")}, content_type="multipart/form-data", follow_redirects=True)
    assert "ค้างตัดสิน 1" in resp.get_data(as_text=True)
    rid = sql(app, "SELECT id FROM intake_rows")[0]["id"]
    assert "ต้องระบุเหตุผล" in c.post(f"/intake/{rid}/accept", data={"_csrf": csrf(c), "reason": ""}, follow_redirects=True).get_data(as_text=True)
    c.post(f"/intake/{rid}/accept", data={"_csrf": csrf(c), "reason": "ยืนยันกับหัวหน้า"})
    assert sql(app, "SELECT status FROM intake_rows")[0]["status"] == "accepted"
    assert c.post(f"/intake/{rid}/delete", data={"_csrf": csrf(c)}).status_code == 404


def test_upload_requires_csrf_and_file(app):
    c = login(app, "storekeeper")
    assert c.post("/intake/upload", data={}).status_code == 400
    assert "กรุณาเลือกไฟล์" in c.post("/intake/upload", data={"_csrf": csrf(c)}, follow_redirects=True).get_data(as_text=True)


def test_viewer_cannot_post_decisions(app, db):
    c = login(app, "viewer")
    assert c.post("/intake/1/accept", data={"_csrf": csrf(c), "reason": "x"}).status_code == 403
    assert c.post("/intake/pull", data={"_csrf": csrf(c)}).status_code == 403


def test_m365_page_never_renders_secret_and_saves(app, db):
    c = login(app, "admin")
    form = {"_csrf": csrf(c), "tenant_id": "contoso.onmicrosoft.com", "client_id": "11111111-1111-1111-1111-111111111111", "client_secret": "SUPERSECRET-VALUE",
            "site_id": "contoso.sharepoint.com,aaa,bbb", "list_id": "22222222-2222-2222-2222-222222222222", "enabled": "1"}
    c.post("/admin/m365", data=form)
    html = c.get("/admin/m365").get_data(as_text=True)
    assert "SUPERSECRET-VALUE" not in html and "ตั้งแล้ว" in html and "contoso.onmicrosoft.com" in html
    assert "SUPERSECRET-VALUE" not in c.get("/intake").get_data(as_text=True)


def test_test_token_button_reports_without_secret(app, db, monkeypatch):
    from envstore import m365cfg, msgraph
    c = login(app, "admin")
    assert "ยังกรอกค่าไม่ครบ" in c.post("/admin/m365/test", data={"_csrf": csrf(c)}, follow_redirects=True).get_data(as_text=True)
    form = {"_csrf": csrf(c), "tenant_id": "contoso.onmicrosoft.com", "client_id": "11111111-1111-1111-1111-111111111111", "client_secret": "SUPERSECRET-VALUE",
            "site_id": "contoso.sharepoint.com,aaa,bbb", "list_id": "22222222-2222-2222-2222-222222222222"}
    c.post("/admin/m365", data=form)

    class Boom:
        def token(self, force=False):
            raise msgraph.GraphError("auth", 401)
    monkeypatch.setattr(m365cfg, "build_client", lambda *a, **k: Boom())
    html = c.post("/admin/m365/test", data={"_csrf": csrf(c)}, follow_redirects=True).get_data(as_text=True)
    assert "auth 401" in html and "SUPERSECRET-VALUE" not in html


def test_sharepoint_columns_csv_lists_item_columns(app):
    body = login(app, "admin").get("/intake/sharepoint-columns.csv").get_data(as_text=True)
    assert "Cnt_EQ_01" in body and "Cond_EQ_01" in body and "Cond_EQ_02" not in body and "EmployeeId" in body       # ผ้าถู (EQ-02) เป็นของสิ้นเปลือง ไม่มีคอลัมน์สภาพ


def test_inspector_pages_escape_and_import(app, db):
    c = login(app, "admin")
    c.post("/admin/inspectors", data={"_csrf": csrf(c), "employee_id": "EMP900", "name": "<script>x</script>", "unit": "U"})
    assert "<script>x</script>" not in c.get("/admin/inspectors").get_data(as_text=True)
    data = b"employee_id,name,unit\nEMP901,\xe0\xb8\x81,U\n"
    c.post("/admin/inspectors/import", data={"_csrf": csrf(c), "file": (io.BytesIO(data), "i.csv")}, content_type="multipart/form-data")
    assert inspectors.find(db, "EMP901") is not None
