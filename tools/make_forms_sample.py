"""สร้างไฟล์ Excel ตัวอย่างแบบไฟล์คำตอบของ Microsoft Forms สำหรับทดสอบนำเข้า
ใช้: python tools/make_forms_sample.py <รหัสตู้> [ไฟล์ปลายทาง (ค่าเริ่ม forms-sample.xlsx)] [รหัสพนักงานที่อยู่ในทะเบียนผู้ตรวจ]"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from shared.envfile import load_env  # noqa: E402

load_env(os.path.join(ROOT, ".env"))
from envstore import db as envdb, formsample  # noqa: E402
from envstore.app import resolve_secret  # noqa: E402

if len(sys.argv) < 2:
    sys.exit(__doc__)
path = os.environ.get("ENV_DATABASE", os.path.join(ROOT, "envstore", "data", "envstore.db"))
con = envdb.connect(path)
try:
    data = formsample.build(con, sys.argv[1], resolve_secret(), employee_id=(sys.argv[3] if len(sys.argv) > 3 else "EMP123"))
except ValueError as e:
    sys.exit(str(e))
out = sys.argv[2] if len(sys.argv) > 2 else "forms-sample.xlsx"
with open(out, "wb") as f:
    f.write(data)
print("สร้างแล้ว:", out)
