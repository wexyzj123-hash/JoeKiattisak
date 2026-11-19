import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "tools"))


def test_release_files_include_envstore_but_no_db_or_tests():
    import build_release
    rel = {os.path.relpath(p, ROOT).replace(os.sep, "/") for p in build_release.files()}
    assert {"envstore/app.py", "envstore/run.py", "envstore/templates/layout.html", "envstore/assets/envstore.css"} <= rel
    assert not any(p.endswith((".db", ".log")) or p.startswith("tests/") or p.endswith(".env") for p in rel)


def test_selfcheck_loads_envstore_app(tmp_path, monkeypatch):
    monkeypatch.setenv("ENV_DATABASE", str(tmp_path / "e.db"))
    monkeypatch.setenv("ENV_SECRET_KEY", "k")
    from envstore.app import create_app
    assert create_app().test_client().get("/login").status_code in (200, 302)
