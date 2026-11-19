import pytest


@pytest.fixture
def app(tmp_path):
    from envstore.app import create_app
    return create_app({"TESTING": True, "DATABASE": str(tmp_path / "env.db"), "SECRET_KEY": "k"})


@pytest.fixture
def client(app):
    return app.test_client()


def csrf(client) -> str:
    with client.session_transaction() as s:
        s["_csrf"] = "tok"
    return "tok"


@pytest.fixture(autouse=True)
def _fresh_login_guard():
    from envstore.views import auth
    from shared.loginguard import LoginGuard
    auth.guard = LoginGuard()
