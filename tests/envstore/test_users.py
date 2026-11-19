from tests.envstore.conftest import csrf
from tests.envstore.helpers import login, sql


def test_viewer_gets_403_on_admin_users(app):
    login(app, "admin")
    c = login(app, "viewer")
    assert c.get("/admin/users").status_code == 403


def test_cannot_demote_or_deactivate_last_admin(app):
    c = login(app, "admin")
    r = c.post(f"/admin/users/{c.uid}", data={"_csrf": csrf(c), "role": "viewer"})
    assert r.status_code == 302
    assert sql(app, "SELECT role, active FROM users WHERE id=?", (c.uid,))[0]["role"] == "admin"
    c.post(f"/admin/users/{c.uid}", data={"_csrf": csrf(c), "role": "admin"})            # ไม่ติ๊ก active = ปิดใช้งาน
    assert sql(app, "SELECT active FROM users WHERE id=?", (c.uid,))[0]["active"] == 1


def test_create_user_validation_errors(app):
    c = login(app, "admin", username="Somchai")
    base = {"_csrf": csrf(c), "name": "สมชาย", "password": "password123", "role": "viewer"}
    c.post("/admin/users", data={**base, "username": "x"})                                # สั้นเกิน
    c.post("/admin/users", data={**base, "username": "okname", "password": "short"})      # รหัสสั้น
    c.post("/admin/users", data={**base, "username": "SOMCHAI"})                          # ซ้ำต่างตัวพิมพ์
    assert len(sql(app, "SELECT id FROM users")) == 1
    c.post("/admin/users", data={**base, "username": "newuser"})
    assert len(sql(app, "SELECT id FROM users")) == 2
