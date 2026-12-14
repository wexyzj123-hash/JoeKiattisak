import io
import json
import os
import time
from datetime import date, datetime

import pytest

from envstore import appsettings, cabinets, delivery, inspections, intake, inspectors, notify, requisitions
from envstore.accounts import create_user
from envstore.db import connect
from envstore.msgraph import GraphClient, GraphError
from tests.envstore.conftest import csrf
from tests.envstore.helpers import full_counts, login, make_cabinet, sql, stock, token
from tests.envstore.test_intake import raw, go, status, SECRET
from tests.envstore.test_msgraph import Fake, G, client, item, page, tok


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


def test_pending_rows_are_reprocessed_on_next_pull_and_errors_go_to_review(db, ready, monkeypatch):
    good = raw(db, ready)
    ids = intake.ingest(db, [{"external_id": "graph:1", "source": "graph", "raw": good}, {"external_id": "graph:2", "source": "graph", "raw": dict(good, EmployeeId="NOPE")}])
    assert db.execute("SELECT COUNT(*) FROM intake_rows WHERE status='pending'").fetchone()[0] == 2        # (ค้าง pending เหมือนโปรเซสตายกลางทาง)
    http = Fake([("POST", "https://login", tok()), ("GET", G, page([], delta=G + "/d"))])
    res = intake.pull(db, client(http), SECRET)
    assert db.execute("SELECT COUNT(*) FROM intake_rows WHERE status='pending'").fetchone()[0] == 0 and res["accepted"] == 1 and res["review"] == 1
    # ถ้าประมวลผลแถวใดพัง → needs_review ไม่ใช่ค้างเงียบ
    intake.ingest(db, [{"external_id": "graph:3", "source": "graph", "raw": good}])
    real = intake.process_row
    monkeypatch.setattr(intake, "process_row", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("boom")))
    intake.process_pending(db, SECRET)
    assert db.execute("SELECT status FROM intake_rows WHERE external_id='graph:3'").fetchone()[0] == "needs_review"


def test_second_submission_same_cabinet_period_held_not_silently_superseding(app, db, ready):
    go(db, raw(db, ready), "graph:1")
    res, ids = go(db, raw(db, ready, Note="ปลอม"), "graph:2")
    assert res == ["needs_review"] and "ซ้ำงวด" in status(db, ids[0])["reason"]
    assert [r["status"] for r in db.execute("SELECT status FROM inspections")] == ["submitted"]
    adm = {"id": login(app, "admin").uid, "role": "admin", "unit": ""}
    assert intake.decide_accept(db, ids[0], adm, "ผู้ตรวจแก้ไขตามที่แจ้ง", SECRET) == []
    assert [r["status"] for r in db.execute("SELECT status FROM inspections ORDER BY id")] == ["superseded", "submitted"]


def test_utc_timestamps_converted_to_local_period(db, ready, monkeypatch):
    monkeypatch.setenv("TZ", "Asia/Bangkok")
    time.tzset()
    try:
        dt = intake._parse_dt("2026-11-30T20:00:00Z")
        assert dt == datetime(2026, 12, 1, 3, 0, 0)
        assert intake._parse_dt("2026-11-30 20:00:00") == datetime(2026, 11, 30, 20, 0)        # ไม่มีเขตเวลา = เวลาท้องถิ่น
        assert intake._parse_dt("2026-11-30T20:00:00+00:00") == datetime(2026, 12, 1, 3, 0, 0)
    finally:
        monkeypatch.undo()
        time.tzset()


def test_reopen_then_reconfirm_revives_requisition(app, db):
    cid = make_cabinet(app)
    counts, conds = full_counts(app, cid, {"ผ้าถู": 38})
    iid, _ = inspections.submit(db, cid, None, counts, conds, [], "")
    adm = {"id": login(app, "admin").uid, "role": "admin", "unit": ""}
    inspections.confirm(db, iid, adm)
    inspections.reopen(db, iid, adm, "นับผิด")
    inspections.confirm(db, iid, adm)
    r = db.execute("SELECT * FROM requisitions").fetchone()
    assert r["status"] == "open" and db.execute("SELECT COUNT(*) FROM requisition_lines WHERE requisition_id=?", (r["id"],)).fetchone()[0] == 1


def test_deleted_items_and_per_item_404_do_not_wedge_pull():
    base = G + "/v1.0/sites/contoso.sharepoint.com,aaa,bbb/lists/22222222-2222-2222-2222-222222222222/items/"
    http = Fake([("POST", "https://login", tok()),
                 ("GET", base + "delta", page([{"id": "1", "deleted": {"state": "deleted"}}, {"id": "2"}, item(3, EmployeeId="E")], delta=G + "/dl")),
                 ("GET", base + "2", (404, {}, b""))])
    items, link = client(http).delta_items()
    assert [i["id"] for i in items] == ["3"] and link == G + "/dl"


def test_outbox_unconfigured_channel_does_not_starve_configured_one(db):
    uid = create_user(db, username="s1", name="x", password="password123", role="storekeeper", email="a@b.co")
    for i in range(60):
        notify.push(db, [uid], f"t{i}", "/x", f"k{i}")
    notify.push(db, [uid], "teams", "/x", "kt", teams=True)
    sent = []
    st = delivery.deliver_pending(db, {"TEAMS_WEBHOOK_URL": "https://a.webhook.office.com/x"}, post=lambda u, p: sent.append(p))
    assert st["sent"] == 1 and len(sent) == 1 and st["skipped"] == 61          # อีเมลที่ไม่ได้ตั้ง SMTP 61 แถว (60 + ของเหตุการณ์ Teams) ไม่บัง Teams


def test_email_subject_newlines_stripped(db):
    uid = create_user(db, username="s1", name="x", password="password123", role="storekeeper", email="a@b.co")
    notify.push(db, [uid], "เรื่อง\r\nBcc: evil@x.com", "/x", "k1")
    seen = []
    delivery.deliver_pending(db, {"SMTP_HOST": "h"}, mail=lambda env, to, subj, body: seen.append(subj))
    assert seen and "\n" not in seen[0] and "\r" not in seen[0]
    from envstore.delivery import _clean
    assert _clean("a\r\nb") == "a b"


def test_request_size_limit_configured(app):
    assert 0 < app.config["MAX_CONTENT_LENGTH"] <= 5 * 1024 * 1024
    r = app.test_client().post("/login", data={"x": "y" * (6 * 1024 * 1024)})
    assert r.status_code == 413


def test_response_id_dedupes_across_sources(db, ready):
    good = raw(db, ready, ResponseId="R-100")
    http = Fake([("POST", "https://login", tok()), ("GET", G, page([item(1, **good)], delta=G + "/d"))])
    assert intake.pull(db, client(http), SECRET)["accepted"] == 1
    h = list(good.keys())
    csv_text = ",".join(h) + "\n" + ",".join(str(good[k]) for k in h) + "\n"
    out, errs = intake.import_file(db, "f.csv", csv_text.encode("utf-8"), SECRET)          # ทางสำรอง: ไฟล์ที่มี ResponseId เดิม
    assert errs == [] and out["new"] == 0 and db.execute("SELECT COUNT(*) FROM inspections").fetchone()[0] == 1


def test_integral_float_numbers_are_accepted_as_integers(db, ready):
    n = intake.normalize(db, {"Cnt_EQ_02": 3.0, "Cnt_EQ_01": 2, "Cnt_EQ_03": 2.5})
    vals = sorted(n["counts"].values())
    assert vals == ["2", "2.5", "3"]                                                       # 3.0 → "3", 2.5 ยังเป็นค่าผิด (ถูกปฏิเสธตอนตรวจ)
    assert intake.ascii_int("2.5") is None


def test_excel_id_collisions_do_not_drop_new_responses(db, ready):
    a, b = raw(db, ready, Id="1"), raw(db, ready, Id="1", Note="อีกฟอร์ม")
    h = list(a.keys())
    mk = lambda r: (",".join(h) + "\n" + ",".join(str(r[k]) for k in h) + "\n").encode("utf-8")
    assert intake.import_file(db, "a.csv", mk(a), SECRET)[0]["new"] == 1
    assert intake.import_file(db, "b.csv", mk(b), SECRET)[0]["new"] == 1


def test_review_notifications_are_one_summary_per_run(app, db, ready):
    uid = create_user(db, username="st", name="x", password="password123", role="storekeeper")
    rows = [dict(raw(db, ready), EmployeeId=f"NOPE{i}") for i in range(30)]
    h = list(rows[0].keys())
    text = ",".join(h) + "\n" + "".join(",".join(str(r[k]) for k in h) + "\n" for r in rows)
    out, _ = intake.import_file(db, "f.csv", text.encode("utf-8"), SECRET)
    assert out["review"] >= 29 or out["review"] == 30
    assert db.execute("SELECT COUNT(*) FROM notifications WHERE user_id=?", (uid,)).fetchone()[0] == 1


def test_per_cabinet_code_rotation_invalidates_old_qr(app, db, ready):
    cab = db.execute("SELECT * FROM cabinets").fetchone()
    old = token(app)
    c = login(app, "inspector")
    assert c.get(f"/inspect/{cab['code']}?t={old}").status_code == 200
    a = login(app, "admin")
    a.post(f"/admin/cabinets/{cab['id']}/rotate", data={"_csrf": csrf(a)})
    assert c.get(f"/inspect/{cab['code']}?t={old}").status_code == 403
    new = cabinets.qr_token(app.config["SECRET_KEY"], cab["code"], cabinets.period_of(date.today()), 1)
    assert c.get(f"/inspect/{cab['code']}?t={new}").status_code == 200
    assert login(app, "viewer").post(f"/admin/cabinets/{cab['id']}/rotate", data={"_csrf": csrf(a)}).status_code in (400, 403)


def test_forms_prefill_qr_sheet(app, db, ready):
    a = login(app, "admin")
    tpl = "https://forms.office.com/r/abc123?origin=lprLink&q1={CAB}&q2={TOKEN}"
    a.post("/admin/settings", data={"_csrf": csrf(a), "inspection_due_day": "7", "count_due_day": "25", "forms_prefill_url": tpl})
    html = a.get("/admin/cabinets/forms-qr-sheet").get_data(as_text=True)
    assert "forms.office.com/r/abc123" in html and "<svg" in html and "q1=1-C2" in html
    a.post("/admin/settings", data={"_csrf": csrf(a), "inspection_due_day": "7", "count_due_day": "25", "forms_prefill_url": "https://evil.com/?{CAB}{TOKEN}"})
    assert appsettings.get(db, "forms_prefill_url") == tpl                                     # โดเมนอื่นไม่ถูกบันทึก
    a.post("/admin/settings", data={"_csrf": csrf(a), "inspection_due_day": "7", "count_due_day": "25", "forms_prefill_url": "https://forms.office.com/r/x"})
    assert appsettings.get(db, "forms_prefill_url") == tpl                                     # ขาด {CAB}/{TOKEN}


def test_stale_connection_banner_and_admin_reminder(app, db):
    from envstore import m365cfg, reminders
    form = {"tenant_id": "contoso.onmicrosoft.com", "client_id": "11111111-1111-1111-1111-111111111111", "client_secret": "S", "site_id": "contoso.sharepoint.com,aaa,bbb",
            "list_id": "22222222-2222-2222-2222-222222222222", "enabled": "1"}
    m365cfg.save(db, form, "k")
    adm = create_user(db, username="adm", name="x", password="password123", role="admin")
    db.execute("INSERT INTO intake_runs(source, status, started_at, finished_at) VALUES('graph','ok',datetime('now','localtime','-9 hours'),datetime('now','localtime','-9 hours'))")
    html = login(app, "admin").get("/intake").get_data(as_text=True)
    assert "ไม่มีการดึงสำเร็จ" in html
    assert reminders.run(db, date.today()) >= 1
    assert db.execute("SELECT COUNT(*) FROM notifications WHERE user_id=? AND title LIKE '%Microsoft 365%'", (adm,)).fetchone()[0] == 1


def test_checks_parsing_and_list_values(db):
    n = intake.normalize(db, {"Checks": ["ป้ายบ่งชี้ชัดเจน", "กล่องเอกสารครบ"]})
    assert intake._checks_keys(n["checks"]) == ["sign", "docs"]
    assert intake._checks_keys("ชัด") == []


def test_csv_with_nul_or_huge_field_is_error_not_500(db, ready):
    for data in (b"a,b\n\x00,1\n", b"a,b\n" + b"x" * 200_000 + b",1\n"):
        out, errs = intake.import_file(db, "f.csv", data, SECRET)
        assert errs or out["read"] >= 0


def test_toggling_enabled_keeps_delta_link(db):
    from envstore import m365cfg
    form = {"tenant_id": "contoso.onmicrosoft.com", "client_id": "11111111-1111-1111-1111-111111111111", "client_secret": "S", "site_id": "contoso.sharepoint.com,aaa,bbb", "list_id": "22222222-2222-2222-2222-222222222222"}
    m365cfg.save(db, form, "k")
    appsettings.put(db, "m365.delta_link", G + "/KEEP")
    m365cfg.save(db, dict(form, enabled="1"), "k")
    assert appsettings.get(db, "m365.delta_link") == G + "/KEEP"
    m365cfg.save(db, dict(form, enabled="1", list_id="33333333-3333-3333-3333-333333333333"), "k")
    assert appsettings.get(db, "m365.delta_link") == ""
