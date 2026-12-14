import pytest

from envstore import cabinets, deletion, inspections, inspectors
from envstore.accounts import create_user
from envstore.db import connect
from tests.envstore.conftest import csrf
from tests.envstore.helpers import full_counts, login, make_cabinet, stock


@pytest.fixture
def db(app):
    con = connect(app.config["DATABASE"])
    yield con
    con.close()


def test_sandbin_has_only_sand_and_goes_through_inspection(app, db):
    stock(app, {"ผ้าถู": 10})
    cid, errs = cabinets.create(db, "SB-01", "ถังทรายโรงงาน 1", "1", "ผลิต 1", kind="sandbin", sand_qty="30")
    assert errs == [] and cid
    std = cabinets.standard(db, cid)
    assert len(std) == 1 and std[0]["name_th"].startswith("กระสอบทราย") and std[0]["required_qty"] == 30
    assert db.execute("SELECT kind FROM cabinets WHERE id=?", (cid,)).fetchone()[0] == "sandbin"
    counts = {std[0]["item_id"]: "12"}
    iid, errors = inspections.submit(db, cid, None, counts, {}, [], "")
    assert errors == []
    assert db.execute("SELECT COUNT(*) FROM requisitions WHERE inspection_id=?", (iid,)).fetchone()[0] == 1       # ขาด 18 กระสอบ → ใบเบิกอัตโนมัติ
    assert cabinets.create(db, "SB-02", "ถัง", "1", "ผลิต 1", kind="sandbin", sand_qty="0")[1]
    assert cabinets.create(db, "SB-03", "ถัง", "1", "ผลิต 1", kind="weird")[1]


def test_sandbin_requires_sand_item(app, db):
    db.execute("UPDATE items SET active=0 WHERE name_th LIKE 'กระสอบทราย%'")
    cid, errs = cabinets.create(db, "SB-09", "ถัง", "1", "ผลิต 1", kind="sandbin")
    assert cid == 0 and any("กระสอบทราย" in e for e in errs)


def test_admin_pages_create_sandbin_and_edit_shows_only_sand(app, db):
    c = login(app, "admin")
    html = c.get("/admin/cabinets").get_data(as_text=True)
    assert 'value="sandbin"' in html and 'name="sand_qty"' in html
    r = c.post("/admin/cabinets", data={"_csrf": csrf(c), "kind": "sandbin", "code": "SB-07", "name_th": "ถังทราย 7", "plant": "2", "unit": "ผลิต 2", "sand_qty": "25"})
    assert r.status_code == 302
    cid = db.execute("SELECT id FROM cabinets WHERE code='SB-07'").fetchone()[0]
    edit = c.get(f"/admin/cabinets/{cid}").get_data(as_text=True)
    assert "กระสอบทราย" in edit and "พลั่ว" not in edit and "ถังทราย" in edit
    dash = c.get("/cabinets?kind=sandbin").get_data(as_text=True)
    assert "SB-07" in dash and "ถังทราย" in dash
    assert "SB-07" not in c.get("/cabinets?kind=cabinet").get_data(as_text=True)


def test_delete_cabinet_hard_when_unused_archive_when_history(app, db):
    c1 = make_cabinet(app, code="DEL01")
    assert deletion.delete_cabinet(db, c1)[0] == "deleted"
    assert db.execute("SELECT COUNT(*) FROM cabinets WHERE id=?", (c1,)).fetchone()[0] == 0
    assert db.execute("SELECT COUNT(*) FROM cabinet_items WHERE cabinet_id=?", (c1,)).fetchone()[0] == 0
    c2 = make_cabinet(app, code="DEL02")
    counts, conds = full_counts(app, c2, {"ผ้าถู": 1})
    inspections.submit(db, c2, None, counts, conds, [], "")
    action, msg = deletion.delete_cabinet(db, c2)
    assert action == "archived" and "ผลตรวจ" in msg
    assert db.execute("SELECT active FROM cabinets WHERE id=?", (c2,)).fetchone()[0] == 0
    assert db.execute("SELECT COUNT(*) FROM inspections WHERE cabinet_id=?", (c2,)).fetchone()[0] >= 1
    assert deletion.delete_cabinet(db, 9999)[0] == "missing"


def test_delete_item_rules(app, db):
    c = login(app, "admin")
    r = c.post("/admin/items", data={"_csrf": csrf(c), "code": "ZZ-1", "name_th": "ของทดสอบ", "unit": "ชิ้น", "max_qty": "5", "consumable": "1"})
    iid = db.execute("SELECT id FROM items WHERE code='ZZ-1'").fetchone()[0]
    assert c.post(f"/admin/items/{iid}/delete", data={"_csrf": csrf(c)}).status_code == 302
    assert db.execute("SELECT COUNT(*) FROM items WHERE id=?", (iid,)).fetchone()[0] == 0
    ids = stock(app, {"ผ้าถู": 5})
    action, msg = deletion.delete_item(db, ids["ผ้าถู"])
    assert action == "archived" and "บัญชีสต็อก" in msg
    assert db.execute("SELECT active FROM items WHERE id=?", (ids["ผ้าถู"],)).fetchone()[0] == 0


def test_delete_inspector_and_rfq_draft(app, db):
    inspectors.upsert(db, "EMP900", "ทดสอบ", "ผลิต 1")
    rid = db.execute("SELECT id FROM inspectors WHERE employee_id='EMP900'").fetchone()[0]
    sk = login(app, "storekeeper")
    assert sk.post(f"/admin/inspectors/{rid}/delete", data={"_csrf": csrf(sk)}).status_code == 403            # ลบทะเบียน = ผู้ดูแลเท่านั้น
    adm = login(app, "admin")
    assert adm.post(f"/admin/inspectors/{rid}/delete", data={"_csrf": csrf(adm)}).status_code == 302
    assert db.execute("SELECT COUNT(*) FROM inspectors WHERE employee_id='EMP900'").fetchone()[0] == 0
    stock(app, {"ผ้าถู": 0})
    db.execute("INSERT INTO rfqs(number, status) VALUES('RFQ-T-1','draft')")
    db.execute("INSERT INTO rfqs(number, status) VALUES('RFQ-T-2','sent')")
    d, s = [r[0] for r in db.execute("SELECT id FROM rfqs ORDER BY id")]
    assert deletion.delete_rfq(db, s)[0] == "blocked"
    assert deletion.delete_rfq(db, d)[0] == "deleted"
    assert db.execute("SELECT COUNT(*) FROM rfqs").fetchone()[0] == 1


def test_non_admin_cannot_delete_cabinet_or_item(app, db):
    cid = make_cabinet(app, code="KEEP1")
    for role in ("storekeeper", "supervisor", "viewer"):
        c = login(app, role)
        assert c.post(f"/admin/cabinets/{cid}/delete", data={"_csrf": csrf(c)}).status_code == 403
        assert c.post("/admin/items/1/delete", data={"_csrf": csrf(c)}).status_code == 403
    assert db.execute("SELECT COUNT(*) FROM cabinets WHERE id=?", (cid,)).fetchone()[0] == 1


def test_confirm_dialogs_never_embed_item_names(app, db):
    c = login(app, "admin")
    c.post("/admin/items", data={"_csrf": csrf(c), "code": "XS-1", "name_th": "a'); alert(1);//", "unit": "ชิ้น", "max_qty": "5", "consumable": "1"})
    html = c.get("/admin/items").get_data(as_text=True)
    assert "confirm('ลบรายการนี้" in html and "alert(1)" not in html.split("confirm(")[1].split(")")[0]


def test_sandbin_intake_row_with_single_question_and_own_forms_qr(app, db):
    from datetime import datetime
    from envstore import appsettings, intake
    cid, _ = cabinets.create(db, "SB-05", "ถังทราย", "1", "ผลิต 1", kind="sandbin", sand_qty="20")
    cab = db.execute("SELECT * FROM cabinets WHERE id=?", (cid,)).fetchone()
    sec = app.config["SECRET_KEY"]
    sand = cabinets.standard(db, cid)[0]["name_th"]
    n = intake.normalize(db, {"รหัสพนักงาน": "E1", "ตู้ที่ตรวจ": "SB-05", "รหัสยืนยันจาก QR": cabinets.current_token(db, sec, cab), sand: "15"})
    hard, soft, ctx = intake.evaluate(db, n, datetime.now(), sec)
    assert hard == []                                                  # ไม่ต้องมีคำถามของอุปกรณ์ตู้อื่น
    c = login(app, "admin")
    form = {"_csrf": csrf(c), "inspection_due_day": "5", "count_due_day": "25"}
    c.post("/admin/settings", data={**form, "forms_prefill_url": "https://forms.office.com/r/a?x={CAB}&y={TOKEN}",
                                    "forms_sand_prefill_url": "https://forms.office.com/r/SAND?x={CAB}&y={TOKEN}"})
    html = c.get("/admin/cabinets/forms-qr-sheet").get_data(as_text=True)
    assert "r/SAND?x=SB-05" in html and "r/a?x=SB-05" not in html
    assert appsettings.get(db, "forms_sand_prefill_url").startswith("https://forms.office.com/r/SAND")


def test_sandbin_condition_checks_labels_and_intake_mapping(app, db):
    from envstore import intake
    assert [l for _, l in inspections.checks_for("sandbin")][0].startswith("ป้ายบอกชื่อถัง")
    assert inspections.checks_for("cabinet") is inspections.CHECKS
    labels = [l for _, l in inspections.SAND_CHECKS]
    assert intake._checks_keys(";".join(labels)) == ["sign", "body", "area"]
    assert intake._checks_keys("ป้ายบ่งชี้ชัดเจน") == ["sign"]                      # ฟอร์มตู้เดิมยังใช้ได้
    cid, _ = cabinets.create(db, "SB-07", "ถัง", "1", "ผลิต 1", kind="sandbin")
    std = cabinets.standard(db, cid)
    iid, errs = inspections.submit(db, cid, None, {std[0]["item_id"]: "20"}, {}, ["sign", "body"], "")
    assert errs == []
    c = login(app, "admin")
    html = c.get(f"/inspections/{iid}").get_data(as_text=True)
    assert "ป้ายบอกชื่อถังทราย" in html and "ตัวตู้/ประตูปกติ" not in html
    page = c.get(f"/inspect/SB-07?t={cabinets.current_token(db, app.config['SECRET_KEY'], db.execute('SELECT * FROM cabinets WHERE id=?', (cid,)).fetchone())}").get_data(as_text=True)
    assert "สภาพถังปกติ" in page
