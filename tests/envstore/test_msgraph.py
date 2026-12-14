import json
from datetime import datetime

import pytest

from envstore import appsettings, cabinets, inspectors, intake, m365cfg, msgraph
from envstore.db import connect
from envstore.msgraph import GraphClient, GraphError
from tests.envstore.helpers import make_cabinet
from tests.envstore.test_intake import raw

G = "https://graph.microsoft.com"
SECRET = "k"


class Fake:
    """http จำลอง: routes = [(method, url-prefix, response|callable)] ตอบตามลำดับที่เจอ; บันทึกทุกคำขอ"""
    def __init__(self, routes):
        self.routes, self.calls = list(routes), []

    def __call__(self, method, url, headers, body, timeout=0):
        self.calls.append((method, url, dict(headers), body))
        for i, (m, prefix, resp) in enumerate(self.routes):
            if m == method and url.startswith(prefix):
                r = resp() if callable(resp) else resp
                if isinstance(r, list):
                    r = r.pop(0) if len(r) > 1 else r[0]
                return r
        raise AssertionError(f"unexpected {method} {url}")


def tok(status=200):
    return (status, {}, json.dumps({"access_token": "TOKEN-VALUE", "expires_in": 3600}).encode())


def page(items, next_link=None, delta=None):
    d = {"value": items}
    if next_link:
        d["@odata.nextLink"] = next_link
    if delta:
        d["@odata.deltaLink"] = delta
    return 200, {}, json.dumps(d).encode()


def client(http, sleeps=None):
    return GraphClient("contoso.onmicrosoft.com", "11111111-1111-1111-1111-111111111111", "SUPERSECRET", "contoso.sharepoint.com,aaa,bbb", "22222222-2222-2222-2222-222222222222",
                       http=http, sleep=(sleeps.append if sleeps is not None else (lambda s: None)))


def item(i, **f):
    from datetime import datetime, timezone
    return {"id": str(i), "createdDateTime": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "fields": f}     # ไม่ตรึงวันที่ — QR token ใช้ได้เฉพาะเดือนนี้/เดือนก่อน


def test_token_requested_once_and_cached():
    http = Fake([("POST", "https://login.microsoftonline.com/contoso.onmicrosoft.com/oauth2/v2.0/token", tok()), ("GET", G, page([], delta=G + "/d1"))])
    c = client(http)
    c.delta_items(); c.delta_items()
    assert sum(1 for m, *_ in http.calls if m == "POST") == 1
    body = [b for m, u, h, b in http.calls if m == "POST"][0].decode()
    assert "client_credentials" in body and "graph.microsoft.com%2F.default" in body


def test_paging_follows_next_then_returns_delta_link():
    http = Fake([("POST", "https://login", tok()),
                 ("GET", G + "/v1.0/sites/", [page([item(1)], next_link=G + "/v1.0/next2"), page([item(2)], delta=G + "/v1.0/delta-final")]),
                 ("GET", G + "/v1.0/next2", page([item(2)], delta=G + "/v1.0/delta-final"))])
    items, link = client(http).delta_items()
    assert [i["id"] for i in items] == ["1", "2"] and link == G + "/v1.0/delta-final"


def test_removed_items_skipped_and_missing_fields_fetched_individually():
    http = Fake([("POST", "https://login", tok()),
                 ("GET", G + "/v1.0/sites/contoso.sharepoint.com,aaa,bbb/lists/22222222-2222-2222-2222-222222222222/items/delta", page([{"id": "5", "@removed": {}}, {"id": "6"}], delta=G + "/dl")),
                 ("GET", G + "/v1.0/sites/contoso.sharepoint.com,aaa,bbb/lists/22222222-2222-2222-2222-222222222222/items/6", (200, {}, json.dumps({"fields": {"EmployeeId": "E1"}}).encode()))])
    items, _ = client(http).delta_items()
    assert [i["id"] for i in items] == ["6"] and items[0]["fields"] == {"EmployeeId": "E1"}


@pytest.mark.parametrize("evil", ["https://evil.example.com/x", "http://graph.microsoft.com/x", "https://graph.microsoft.com.evil.com/x", "https://graph.microsoft.com:8443/x", "https://user@graph.microsoft.com/x"])
def test_next_link_to_other_host_is_refused_and_never_requested(evil):
    http = Fake([("POST", "https://login", tok()), ("GET", G + "/v1.0/sites/", page([item(1)], next_link=evil))])
    with pytest.raises(GraphError) as e:
        client(http).delta_items()
    assert e.value.kind == "bad_host" and all(not u.startswith(evil) for _m, u, *_ in http.calls)


def test_delta_link_on_other_host_refused():
    http = Fake([("POST", "https://login", tok()), ("GET", G + "/v1.0/sites/", page([], delta="https://evil.example.com/delta"))])
    with pytest.raises(GraphError):
        client(http).delta_items()


def test_429_retry_after_honoured_and_capped_then_success():
    sleeps = []
    http = Fake([("POST", "https://login", tok()), ("GET", G, [(429, {"Retry-After": "7"}, b""), (429, {"retry-after": "9999"}, b""), page([], delta=G + "/d")])])
    items, link = client(http, sleeps).delta_items()
    assert sleeps == [7.0, msgraph.MAX_WAIT] and link == G + "/d"


def test_server_errors_exhaust_retries_without_leaking_secret():
    http = Fake([("POST", "https://login", tok()), ("GET", G, (503, {}, b"internal: SUPERSECRET leaked?"))])
    with pytest.raises(GraphError) as e:
        client(http).delta_items()
    assert "SUPERSECRET" not in str(e.value) and e.value.kind == "http" and e.value.status == 503


def test_401_refreshes_token_once():
    tokens = []
    http = Fake([("POST", "https://login", lambda: (tokens.append(1) or tok())), ("GET", G, [(401, {}, b""), page([], delta=G + "/d")])])
    client(http).delta_items()
    assert len(tokens) == 2


def test_auth_failure_is_graph_error():
    http = Fake([("POST", "https://login", (401, {}, b'{"error":"invalid_client","secret":"SUPERSECRET"}'))])
    with pytest.raises(GraphError) as e:
        client(http).delta_items()
    assert e.value.kind == "auth" and "SUPERSECRET" not in str(e.value)


# ---------------- pull → ตารางพัก ----------------
@pytest.fixture
def db(app):
    con = connect(app.config["DATABASE"])
    yield con
    con.close()


@pytest.fixture
def ready(app, db):
    cid = make_cabinet(app)
    inspectors.upsert(db, "EMP123", "สมชาย ใจดี", "ผลิต 1")
    return cid


def test_pull_ingests_accepts_and_stores_delta_after_success(db, ready):
    good = raw(db, ready)
    http = Fake([("POST", "https://login", tok()), ("GET", G, page([item(1, **good), item(2, **dict(good, EmployeeId="NOPE"))], delta=G + "/v1.0/DELTA1"))])
    res = intake.pull(db, client(http), SECRET)
    assert res["status"] == "ok" and (res["fetched"], res["new"], res["accepted"], res["review"]) == (2, 2, 1, 1)
    assert appsettings.get(db, "m365.delta_link") == G + "/v1.0/DELTA1"


def test_pull_twice_same_items_no_duplicates(db, ready):
    good = raw(db, ready)
    mk = lambda: Fake([("POST", "https://login", tok()), ("GET", G, page([item(1, **good)], delta=G + "/v1.0/D"))])
    intake.pull(db, client(mk()), SECRET)
    res = intake.pull(db, client(mk()), SECRET)
    assert res["new"] == 0 and db.execute("SELECT COUNT(*) FROM intake_rows").fetchone()[0] == 1 and db.execute("SELECT COUNT(*) FROM inspections").fetchone()[0] == 1


def test_pull_uses_stored_delta_and_falls_back_on_410(db, ready):
    good = raw(db, ready)
    appsettings.put(db, "m365.delta_link", G + "/v1.0/OLDTOKEN")
    http = Fake([("POST", "https://login", tok()), ("GET", G + "/v1.0/OLDTOKEN", (410, {}, b"")), ("GET", G + "/v1.0/sites/", page([item(1, **good)], delta=G + "/v1.0/NEW"))])
    res = intake.pull(db, client(http), SECRET)
    assert res["status"] == "ok" and res["new"] == 1 and appsettings.get(db, "m365.delta_link") == G + "/v1.0/NEW"


def test_pull_failure_recorded_and_delta_link_not_advanced(db, ready):
    appsettings.put(db, "m365.delta_link", G + "/v1.0/KEEP")
    http = Fake([("POST", "https://login", tok()), ("GET", G, (500, {}, b""))])
    res = intake.pull(db, client(http), SECRET)
    run = db.execute("SELECT * FROM intake_runs ORDER BY id DESC").fetchone()
    assert res["status"] == "error" and run["status"] == "error" and "http 500" in run["error"]
    assert appsettings.get(db, "m365.delta_link") == G + "/v1.0/KEEP"


def test_pull_if_configured_gating(app, db, monkeypatch):
    assert intake.pull_if_configured(db, SECRET) is None
    form = {"tenant_id": "contoso.onmicrosoft.com", "client_id": "11111111-1111-1111-1111-111111111111", "client_secret": "SUPERSECRET", "site_id": "contoso.sharepoint.com,aaa,bbb",
            "list_id": "22222222-2222-2222-2222-222222222222"}
    assert m365cfg.save(db, form, SECRET) == []
    assert intake.pull_if_configured(db, SECRET) is None                    # ยังไม่ติ๊กเปิด
    assert m365cfg.save(db, dict(form, enabled="1"), SECRET) == []
    http = Fake([("POST", "https://login", tok()), ("GET", G, page([], delta=G + "/d"))])
    monkeypatch.setattr(m365cfg, "build_client", lambda d, s, **k: client(http))
    assert intake.pull_if_configured(db, SECRET)["status"] == "ok"
    db.execute("INSERT INTO intake_runs(source, status) VALUES('graph','running')")
    assert intake.pull_if_configured(db, SECRET) is None                    # มีรอบที่กำลังรันอยู่


def test_secret_is_encrypted_at_rest_and_not_shown(app, db):
    form = {"tenant_id": "contoso.onmicrosoft.com", "client_id": "11111111-1111-1111-1111-111111111111", "client_secret": "SUPERSECRET", "site_id": "contoso.sharepoint.com,aaa,bbb",
            "list_id": "22222222-2222-2222-2222-222222222222"}
    m365cfg.save(db, form, SECRET)
    stored = db.execute("SELECT value FROM app_settings WHERE key='m365.client_secret'").fetchone()[0]
    assert stored.startswith("enc1:") and "SUPERSECRET" not in stored
    assert m365cfg.get(db, SECRET)["client_secret"] == "SUPERSECRET" and m365cfg.get(db, "other-key")["client_secret"] == ""
    assert "SUPERSECRET" not in json.dumps(m365cfg.view(db, SECRET))
    m365cfg.save(db, dict(form, client_secret=""), SECRET)                   # ว่าง = คงเดิม
    assert m365cfg.get(db, SECRET)["client_secret"] == "SUPERSECRET"
    m365cfg.save(db, dict(form, clear_secret="1"), SECRET)
    assert m365cfg.get(db, SECRET)["client_secret"] == ""


@pytest.mark.parametrize("field,val", [("tenant_id", "bad tenant!"), ("client_id", "not-a-guid"), ("site_id", "x y"), ("list_id", "zzz"), ("client_secret", "has space")])
def test_m365_settings_validation(db, field, val):
    form = {"tenant_id": "contoso.onmicrosoft.com", "client_id": "11111111-1111-1111-1111-111111111111", "site_id": "contoso.sharepoint.com,aaa,bbb", "list_id": "22222222-2222-2222-2222-222222222222"}
    form[field] = val
    assert m365cfg.save(db, form, SECRET)
    assert appsettings.get(db, "m365.tenant_id") == ""


def test_columns_with_field_n_internal_names_are_mapped_by_display_name(db, ready):
    """รายการที่สร้างจาก CSV มีชื่อภายใน field_1... — ระบบต้องอ่านโดยใช้ชื่อที่แสดงได้"""
    good = raw(db, ready)
    keys = list(good.keys())
    internal = {k: f"field_{i}" for i, k in enumerate(keys, 1)}
    fields = {internal[k]: v for k, v in good.items()}
    base = G + "/v1.0/sites/contoso.sharepoint.com,aaa,bbb/lists/22222222-2222-2222-2222-222222222222"
    cols = json.dumps({"value": [{"name": internal[k], "displayName": k} for k in keys]}).encode()
    http = Fake([("POST", "https://login", tok()), ("GET", base + "/columns", (200, {}, cols)), ("GET", G, page([item(1, **fields)], delta=G + "/v1.0/D"))])
    res = intake.pull(db, client(http), SECRET)
    assert res["status"] == "ok" and res["accepted"] == 1


def test_columns_failure_falls_back_to_internal_names(db, ready):
    good = raw(db, ready)
    http = Fake([("POST", "https://login", tok()), ("GET", G + "/v1.0/sites/contoso.sharepoint.com,aaa,bbb/lists/22222222-2222-2222-2222-222222222222/columns", (403, {}, b"")),
                 ("GET", G, page([item(1, **good)], delta=G + "/v1.0/D"))])
    assert intake.pull(db, client(http), SECRET)["accepted"] == 1


def test_site_path_form_is_accepted_and_builds_graph_url(db):
    from envstore import m365cfg
    form = {"tenant_id": "contoso.onmicrosoft.com", "client_id": "11111111-1111-1111-1111-111111111111", "client_secret": "S", "site_id": "contoso.sharepoint.com:/sites/AIAT-DXChampion",
            "list_id": "22222222-2222-2222-2222-222222222222"}
    assert m365cfg.save(db, form, "k") == []
    for bad in ("contoso.sharepoint.com:/sites/a b", "evil.com:/sites/../x", "contoso.sharepoint.com:/teams/x"):
        assert m365cfg.save(db, dict(form, site_id=bad), "k")
    c = GraphClient("t", "11111111-1111-1111-1111-111111111111", "S", "contoso.sharepoint.com:/sites/AIAT-DXChampion", "22222222-2222-2222-2222-222222222222", http=None)
    assert c._base() == G + "/v1.0/sites/contoso.sharepoint.com:/sites/AIAT-DXChampion:/lists/22222222-2222-2222-2222-222222222222"
    http = Fake([("POST", "https://login", tok()), ("GET", G + "/v1.0/sites/contoso.sharepoint.com:/sites/AIAT-DXChampion:/lists/22222222-2222-2222-2222-222222222222/items/delta", page([], delta=G + "/d"))])
    c2 = GraphClient("contoso.onmicrosoft.com", "11111111-1111-1111-1111-111111111111", "S", "contoso.sharepoint.com:/sites/AIAT-DXChampion:", "22222222-2222-2222-2222-222222222222", http=http, sleep=lambda s: None)
    assert c2.delta_items()[1] == G + "/d"
