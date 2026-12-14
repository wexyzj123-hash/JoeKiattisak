"""สร้างโลกสาธิต (ข้อมูลสมมติ) ของ Environment Store แล้วเปิดเซิร์ฟเวอร์ที่พอร์ต 5392 ให้ tools/env_manual_shots.js จับภาพหน้าจอสำหรับคู่มือ
ใช้: python tools/env_manual_world.py   (ค้างไว้จนกว่าจะปิดเอง)"""
import datetime
import os
import random
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
d = tempfile.mkdtemp()
os.environ.update(ENV_DATABASE=os.path.join(d, "demo.db"), ENV_SECRET_KEY="demo-key-" + "x" * 40, SSO_SECRET="demo-sso-" + "y" * 40)
from envstore import cabinets, inspections, inspectors, intake, ledger, requisitions  # noqa: E402
from envstore.accounts import create_user  # noqa: E402
from envstore.app import create_app  # noqa: E402
from envstore.db import connect  # noqa: E402

app = create_app()
con = connect(app.config["DATABASE"])
random.seed(7)
ids = {r["name_th"].split(" ")[0]: r["id"] for r in con.execute("SELECT id, name_th FROM items")}
for name, qty in {"ผ้าถู": 56, "ถุงมือยาง": 30, "พลั่ว": 12, "กระสอบทราย": 340, "ไฟฉาย": 10, "รองเท้าบูท": 8, "ถุงขยะ": 40, "โรลปลั๊กไฟ": 6, "สายยาง": 4, "ปั๊มสูบน้ำ": 3, "สลิงผ้าใบ": 5}.items():
    ledger.receive(con, ids[name], qty)
for i in range(29, 0, -1):          # ประวัติเคลื่อนไหวสำหรับกราฟ
    day = (datetime.datetime.now() - datetime.timedelta(days=i)).strftime("%Y-%m-%d")
    for _ in range(random.randint(0, 2)):
        con.execute("INSERT INTO movements(item_id,kind,qty,created_at) VALUES(?,?,?,?)", (random.choice(list(ids.values())), "receipt", random.randint(5, 40), day + " 10:00:00"))
    for _ in range(random.randint(0, 2)):
        con.execute("INSERT INTO movements(item_id,kind,qty,created_at) VALUES(?,?,?,?)", (random.choice(list(ids.values())), "issue", -random.randint(1, 8), day + " 14:00:00"))
users = {}
for u, name, role, unit in (("admin", "ผู้ดูแลระบบ", "admin", ""), ("store1", "สมศรี สโตร์", "storekeeper", ""), ("sv1", "สมชาย หัวหน้า", "supervisor", "ผลิต 1"),
                            ("insp1", "สมหญิง ผู้ตรวจ", "inspector", "ผลิต 1"), ("viewer1", "ผู้ดูข้อมูล", "viewer", "")):
    users[u] = create_user(con, username=u, name=name, password="demo-pass-123", role=role, unit=unit, email=f"{u}@example.test")
for emp, name, unit in (("EMP001", "สมหญิง ผู้ตรวจ", "ผลิต 1"), ("EMP002", "วิชัย ใจดี", "ผลิต 1"), ("EMP003", "นภา สว่างใจ", "ผลิต 2")):
    inspectors.upsert(con, emp, name, unit)
cid1, _ = cabinets.create(con, "1-C1", "ตู้เก็บอุปกรณ์ฉุกเฉินโรงขยะ", "โรงงาน 1", "ผลิต 1")
cid2, _ = cabinets.create(con, "1-C2", "ตู้ระบบบำบัดน้ำเสีย", "โรงงาน 1", "ผลิต 1")
cid3, _ = cabinets.create(con, "2-C1", "ตู้โรงขยะ", "โรงงาน 2", "ผลิต 2")
cid4, errs = cabinets.create(con, "SB-01", "ถังทรายหน้าโรงสี", "โรงงาน 1", "ผลิต 1", kind="sandbin", sand_qty="20")
assert cid4, errs


def counts(cid, short=None):
    std = cabinets.standard(con, cid)
    c = {s["item_id"]: str(s["required_qty"] - (short or {}).get(s["name_th"].split(" ")[0], 0)) for s in std}
    cond = {s["item_id"]: "ok" for s in std if not s["consumable"]}
    return c, cond


c, cond = counts(cid2, {"ผ้าถู": 12, "ถุงมือยาง": 3})
iid2, _ = inspections.submit(con, cid2, users["insp1"], c, cond, ["sign", "phone", "docs", "body"], "ตู้เรียบร้อย ผ้าถูหายไปบางส่วน")
c, cond = counts(cid4, {"กระสอบทราย": 6})
iid4, _ = inspections.submit(con, cid4, None, c, cond, [], "", source="forms", employee_id="EMP002", inspector_name="วิชัย ใจดี")
c, cond = counts(cid1)
iid1, _ = inspections.submit(con, cid1, users["insp1"], c, cond, ["sign", "phone", "docs", "body", "wheel", "area"], "")
inspections.confirm(con, iid1, {"id": users["sv1"], "role": "supervisor", "unit": "ผลิต 1"})
rid = con.execute("SELECT id FROM requisitions WHERE inspection_id=?", (iid2,)).fetchone()[0]
lines = {l["name_th"].split(" ")[0]: l["id"] for l in requisitions.lines(con, rid)}
requisitions.prepare(con, rid, {lines["ผ้าถู"]: "12", lines["ถุงมือยาง"]: "3"}, (datetime.datetime.now() + datetime.timedelta(days=1)).strftime("%Y-%m-%dT09:30"), user_id=users["store1"])
# แถวจาก Forms ที่ถูกพัก (รหัสพนักงานไม่อยู่ในทะเบียน)
c3, cond3 = counts(cid3)
raw = {"EmployeeId": "EMP999", "FullName": "คนไม่รู้จัก", "CabinetCode": "2-C1", "QrToken": cabinets.current_token(con, app.config["SECRET_KEY"], con.execute("SELECT * FROM cabinets WHERE code='2-C1'").fetchone()),
       "Created": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")}
for s in cabinets.standard(con, cid3):
    code = con.execute("SELECT code FROM items WHERE id=?", (s["item_id"],)).fetchone()[0].replace("-", "_")
    raw[f"Cnt_{code}"] = str(s["required_qty"])
    if not s["consumable"]:
        raw[f"Cond_{code}"] = "ปกติ"
ids_ = intake.ingest(con, [{"external_id": "demo:1", "source": "excel", "raw": raw}])
intake.process_row(con, ids_[0], app.config["SECRET_KEY"])
con.commit()
print("READY", d, flush=True)
from waitress import serve  # noqa: E402

serve(app, host="127.0.0.1", port=5392)
