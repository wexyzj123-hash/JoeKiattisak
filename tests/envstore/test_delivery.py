import pytest

from envstore import delivery, notify
from envstore.accounts import create_user
from envstore.db import connect
from tests.envstore.conftest import csrf
from tests.envstore.helpers import login, sql


@pytest.fixture
def db(app):
    con = connect(app.config["DATABASE"])
    yield con
    con.close()


def _user(db, email="a@aiat.co.th", role="storekeeper"):
    return create_user(db, username=f"u{role}{email[:3]}", name="x", password="password123", role=role, email=email)


ENV = {"SMTP_HOST": "smtp.test", "SMTP_PORT": "587", "SMTP_TLS": "starttls", "SMTP_USER": "u", "SMTP_PASSWORD": "TOPSECRET", "SMTP_FROM": "env@aiat.co.th",
       "TEAMS_WEBHOOK_URL": "https://aiat.webhook.office.com/webhookb2/x", "ENVSTORE_URL": "http://10.0.0.5:5300"}


def test_push_enqueues_email_once_and_teams_once_per_event(db):
    uid = _user(db)
    assert notify.push(db, [uid], "ของถึง Min", "/rfq/suggest", "k1", teams=True) == 1
    assert notify.push(db, [uid], "ของถึง Min", "/rfq/suggest", "k1", teams=True) == 0
    assert [r["channel"] for r in sql_rows(db)] == ["email", "teams"]


def sql_rows(db):
    return db.execute("SELECT * FROM outbox ORDER BY id").fetchall()


def test_deliver_sends_with_absolute_link_and_marks_sent(db):
    notify.push(db, [_user(db)], "เรื่อง", "/rfq/suggest", "k2", teams=True)
    sent = {"mail": [], "post": []}
    st = delivery.deliver_pending(db, ENV, mail=lambda env, to, subj, body: sent["mail"].append((to, subj, body)), post=lambda url, payload: sent["post"].append((url, payload)))
    assert st == {"sent": 2, "failed": 0, "skipped": 0}
    assert sent["mail"][0][0] == "a@aiat.co.th" and "http://10.0.0.5:5300/rfq/suggest" in sent["mail"][0][2]
    assert "http://10.0.0.5:5300/rfq/suggest" in sent["post"][0][1]["text"]
    assert {r["status"] for r in sql_rows(db)} == {"sent"}


def test_unconfigured_channels_are_skipped_not_failed(db):
    notify.push(db, [_user(db)], "เรื่อง", "/x", "k3", teams=True)
    assert delivery.deliver_pending(db, {}) == {"sent": 0, "failed": 0, "skipped": 2}
    assert {r["status"] for r in sql_rows(db)} == {"pending"}


def test_failure_retries_then_fails_and_error_has_no_secret(db):
    notify.push(db, [_user(db)], "เรื่อง", "/x", "k4")
    def boom(*a, **k):
        raise RuntimeError("smtp password TOPSECRET rejected")
    for _ in range(delivery.MAX_ATTEMPTS):
        delivery.deliver_pending(db, ENV, mail=boom)
    r = sql_rows(db)[0]
    assert r["status"] == "failed" and r["attempts"] == delivery.MAX_ATTEMPTS and "TOPSECRET" not in r["last_error"] and r["last_error"] == "RuntimeError"


@pytest.mark.parametrize("url,ok", [("https://aiat.webhook.office.com/x", True), ("http://aiat.webhook.office.com/x", False), ("https://evil.example.com/x", False),
                                    ("https://webhook.office.com.evil.com/x", False), ("https://user:pw@x.webhook.office.com/", False), ("https://x.webhook.office.com:8443/", False)])
def test_teams_host_allow_list(url, ok):
    assert delivery.teams_ok(url) is ok


def test_bad_teams_url_marks_failed_attempt_not_sent(db):
    notify.push(db, [_user(db)], "เรื่อง", "/x", "k5", teams=True)
    called = []
    env = dict(ENV, TEAMS_WEBHOOK_URL="https://evil.example.com/x")
    delivery.deliver_pending(db, env, mail=lambda *a: None, post=lambda *a: called.append(1))
    assert called == [] and [r["status"] for r in sql_rows(db) if r["channel"] == "teams"] == ["pending"]


def test_user_email_validation_on_admin_form(app):
    c = login(app, "admin")
    c.post("/admin/users", data={"_csrf": csrf(c), "username": "okuser", "name": "x", "password": "password123", "role": "viewer", "email": "not-an-email"})
    assert sql(app, "SELECT 1 FROM users WHERE username='okuser'") == []
    c.post("/admin/users", data={"_csrf": csrf(c), "username": "okuser", "name": "x", "password": "password123", "role": "viewer", "email": "ok@aiat.co.th"})
    assert sql(app, "SELECT email FROM users WHERE username='okuser'")[0]["email"] == "ok@aiat.co.th"
