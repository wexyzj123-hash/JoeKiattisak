"""ตรวจว่าทำไมไฟล์ในโฟลเดอร์นำเข้า (ENV_INTAKE_DIR) ไม่เข้าระบบ — รันบนเซิร์ฟเวอร์ในโฟลเดอร์ติดตั้ง (พิมพ์ chcp 65001 ก่อนเพื่อให้เห็นภาษาไทย)
ใช้: .venv\\Scripts\\python tools\\intake_check.py          (แค่ตรวจ ไม่นำเข้า)
     .venv\\Scripts\\python tools\\intake_check.py --run    (ลองนำเข้า 1 รอบทันที แล้วแสดงผล)"""
import os
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:  # noqa: BLE001
    pass
from shared.envfile import load_env  # noqa: E402

load_env(os.path.join(ROOT, ".env"))
from envstore import db as envdb, intake  # noqa: E402
from envstore.app import resolve_secret  # noqa: E402

folder = os.environ.get("ENV_INTAKE_DIR", "").strip()
print("ENV_INTAKE_DIR =", repr(folder) if folder else "(ไม่ได้ตั้ง — ใส่ใน .env แล้ว RestartPortal.bat)")
if not folder:
    sys.exit(1)
print("โฟลเดอร์มีอยู่:", os.path.isdir(folder))
if os.path.isdir(folder):
    for n in sorted(os.listdir(folder)):
        p = os.path.join(folder, n)
        if os.path.isfile(p):
            st = os.stat(p)
            tag = "อ่านได้" if n.lower().endswith((".xlsx", ".csv")) and not n.startswith(("~$", ".")) else "ถูกข้าม (ไม่ใช่ .xlsx/.csv หรือเป็นไฟล์ชั่วคราว/ซ่อน)"
            print(f"  {n}  ขนาด {st.st_size:,} B  แก้ไขเมื่อ {int(time.time() - st.st_mtime)} วินาทีก่อน  [{tag}]")
dbp = os.environ.get("ENV_DATABASE", os.path.join(ROOT, "envstore", "data", "envstore.db"))
print("ฐานข้อมูล:", dbp, "| มีอยู่:", os.path.isfile(dbp))
if not os.path.isfile(dbp):
    sys.exit("ไม่พบฐานข้อมูล — รันในโฟลเดอร์ติดตั้งบนเซิร์ฟเวอร์ที่ใช้งานจริง")
con = envdb.connect(dbp)
print("ผู้ตรวจในทะเบียน:", con.execute("SELECT COUNT(*) FROM inspectors WHERE active=1").fetchone()[0], "คน")
if "--run" in sys.argv:
    print("ผลนำเข้า 1 รอบ:", intake.import_folder(con, folder, resolve_secret()))
print("แถวล่าสุดในตารางพัก:")
for r in con.execute("SELECT id, source, status, substr(reason,1,150) reason FROM intake_rows ORDER BY id DESC LIMIT 5"):
    print("  ", dict(r))
