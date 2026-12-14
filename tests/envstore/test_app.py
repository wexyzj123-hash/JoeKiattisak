import pytest

from envstore.db import connect


def test_app_boots_and_schema_created(app):
    con = connect(app.config["DATABASE"])
    names = {r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    for t in ("users", "app_settings", "items", "movements", "stock_counts", "stock_count_lines", "rfqs", "rfq_lines", "doc_counters"):
        assert t in names


def test_theme_assets_served(client):
    assert client.get("/static/theme.css").status_code == 200
    assert client.get("/static/theme.js").status_code == 200


def test_post_without_csrf_is_400(client):
    assert client.post("/login", data={}).status_code == 400


def test_secret_key_required(tmp_path, monkeypatch):
    from envstore.app import create_app
    monkeypatch.delenv("ENV_SECRET_KEY", raising=False)
    monkeypatch.delenv("SSO_SECRET", raising=False)
    with pytest.raises(RuntimeError):
        create_app({"DATABASE": str(tmp_path / "x.db")})
