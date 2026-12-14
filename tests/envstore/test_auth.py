import pytest

from tests.envstore.conftest import csrf
from tests.envstore.helpers import login, sql


def _setup(client):
    return client.post("/setup", data={"_csrf": csrf(client), "username": "boss", "name": "หัวหน้า", "password": "password123", "password2": "password123"})


def test_setup_creates_first_admin_then_404(client):
    assert client.get("/login").status_code == 302 and client.get("/login").headers["Location"].endswith("/setup")
    assert _setup(client).status_code == 302
    assert client.get("/setup").status_code == 404


def test_login_ok_and_wrong_password(app, client):
    _setup(client)
    c = app.test_client()
    r = c.post("/login", data={"_csrf": csrf(c), "username": "boss", "password": "wrong-pass"})
    assert r.status_code == 200 and "ไม่ถูกต้อง" in r.get_data(as_text=True)
    with c.session_transaction() as s:
        assert "uid" not in s
    r = c.post("/login", data={"_csrf": csrf(c), "username": "boss", "password": "password123"})
    assert r.status_code == 302


def test_login_lockout_after_5_failures_429(app, client):
    from envstore.views import auth
    auth.guard = auth.LoginGuard()
    _setup(client)
    c = app.test_client()
    for _ in range(5):
        c.post("/login", data={"_csrf": csrf(c), "username": "boss", "password": "bad-password"})
    assert c.post("/login", data={"_csrf": csrf(c), "username": "boss", "password": "password123"}).status_code == 429


def test_next_param_rejects_external_url(app, client):
    _setup(client)
    c = app.test_client()
    r = c.post("/login", data={"_csrf": csrf(c), "username": "boss", "password": "password123", "next": "//evil.com"})
    assert r.headers["Location"] == "/"


def test_anonymous_redirects_to_login(app, client):
    _setup(client)
    r = app.test_client().get("/admin/users")
    assert r.status_code == 302 and "/login" in r.headers["Location"]


def test_safety_loginguard_reexport_still_works():
    from safety.loginguard import LoginGuard as A
    from shared.loginguard import LoginGuard as B
    assert A is B
