"""ไล่กดทุกลิงก์/ปุ่มในหน้าจริง: ลิงก์ที่ผู้ใช้เห็นต้องเปิดได้ (ไม่ 404/500/403) และปุ่มฟอร์ม POST ต้องชี้ไปยังเส้นทางที่มีอยู่"""
import re
from urllib.parse import urlsplit

import pytest
from werkzeug.exceptions import MethodNotAllowed, NotFound

from envstore import inspections, inspectors, requisitions
from envstore.db import connect
from tests.envstore.conftest import csrf
from tests.envstore.helpers import full_counts, login, make_cabinet, stock

HREF = re.compile(r'<a\b[^>]*?href="([^"#][^"]*)"', re.S)
FORM = re.compile(r'<form\b[^>]*?method="post"[^>]*?action="([^"]+)"', re.S | re.I)
SKIP = ("/static/", "/logout", "/admin/cabinets/qr-sheet", "/admin/cabinets/forms-qr-sheet")


@pytest.fixture
def seeded(app):
    stock(app, {"ผ้าถู": 100, "ถุงมือยาง": 5})
    cid = make_cabinet(app)
    con = connect(app.config["DATABASE"])
    inspectors.upsert(con, "EMP123", "สมชาย", "ผลิต 1")
    counts, conds = full_counts(app, cid, {"ผ้าถู": 38, "ถุงมือยาง": 1})
    iid, _ = inspections.submit(con, cid, None, counts, conds, [], "")
    rid = con.execute("SELECT id FROM requisitions WHERE inspection_id=?", (iid,)).fetchone()[0]
    lines = {l["name_th"].split(" ")[0]: l["id"] for l in requisitions.lines(con, rid)}
    requisitions.prepare(con, rid, {lines["ผ้าถู"]: "12", lines["ถุงมือยาง"]: "3"}, "2026-12-30T09:30", user_id=None)
    con.commit()
    con.close()
    return {"cid": cid, "iid": iid, "rid": rid}


def _crawl(app, c, start="/", depth=2):
    seen, queue, bad, forms = set(), [(start, 0)], [], set()
    while queue:
        url, d = queue.pop(0)
        path = urlsplit(url).path
        if url in seen or any(path.startswith(s) for s in SKIP):
            continue
        seen.add(url)
        r = c.get(url)
        if r.status_code != 200:
            bad.append((url, r.status_code))
            continue
        if "text/html" not in (r.content_type or ""):                      # ไฟล์ดาวน์โหลด (Excel/PDF/SVG) — เปิดได้ก็พอ
            continue
        html = r.get_data(as_text=True)
        for f in FORM.findall(html):
            forms.add(f.replace("&amp;", "&"))
        if d < depth:
            for h in HREF.findall(html):
                h = h.replace("&amp;", "&")
                if h.startswith("/") and not h.startswith("//") and not h.endswith((".xlsx", ".csv")) and "export" not in h:
                    queue.append((h, d + 1))
    adapter = app.url_map.bind("localhost")
    missing = []
    for f in forms:
        p = urlsplit(f).path
        try:
            adapter.match(re.sub(r"/\d+(?=/|$)", "/1", p), method="POST")
        except (NotFound, MethodNotAllowed):
            missing.append(f)
    return bad, missing, len(seen)


@pytest.mark.parametrize("role", ["admin", "storekeeper", "supervisor", "inspector", "viewer"])
def test_every_visible_link_opens_and_every_post_form_has_a_route(app, seeded, role):
    c = login(app, role, unit="ผลิต 1")
    bad, missing, n = _crawl(app, c)
    assert n > 8
    assert bad == [], bad
    assert missing == [], missing


def test_cabinet_detail_filters_and_remind(app, seeded):
    c = login(app, "admin")
    html = c.get(f"/cabinets/{seeded['cid']}").get_data(as_text=True)
    assert "ประวัติการตรวจย้อนหลัง" in html and "RQ-" in html and "รายการมาตรฐานในตู้" in html
    assert c.get("/cabinets/9999").status_code == 404
    page = c.get("/cabinets?status=short").get_data(as_text=True)
    assert "ดูผลตรวจ" in page and "ใบเบิก RQ-" in page
    assert "ไม่พบตู้ตามตัวกรอง" in c.get("/cabinets?status=overdue&q=zzz").get_data(as_text=True)
    assert "ไม่พบตู้ตามตัวกรอง" in c.get("/cabinets?q=ไม่มีตู้นี้").get_data(as_text=True)
    assert c.get("/cabinets/export.xlsx?status=short").status_code == 200
    # แจ้งเตือน: ตู้ที่ส่งผลแล้ว → ไม่ส่ง; ตู้ที่ยังไม่ส่ง → ส่ง
    r = c.post(f"/cabinets/{seeded['cid']}/remind", data={"_csrf": csrf(c), "next": "//evil.test"}, follow_redirects=False)
    assert r.status_code == 302 and "evil.test" not in r.headers["Location"]
    cid2 = make_cabinet(app, code="CAB77")
    con = connect(app.config["DATABASE"])
    from envstore.accounts import create_user
    create_user(con, username="sv77", name="หัวหน้า", password="password123", role="supervisor", unit="ผลิต 1")
    r = c.post(f"/cabinets/{cid2}/remind", data={"_csrf": csrf(c)})
    assert r.status_code == 302
    assert con.execute("SELECT COUNT(*) FROM notifications WHERE title LIKE '%CAB77%'").fetchone()[0] >= 1
    n1 = con.execute("SELECT COUNT(*) FROM notifications").fetchone()[0]
    c.post(f"/cabinets/{cid2}/remind", data={"_csrf": csrf(c)})
    assert con.execute("SELECT COUNT(*) FROM notifications").fetchone()[0] == n1       # ซ้ำวันเดียวกันไม่เพิ่ม
    v = login(app, "viewer")
    assert v.post(f"/cabinets/{cid2}/remind", data={"_csrf": csrf(v)}).status_code == 403
