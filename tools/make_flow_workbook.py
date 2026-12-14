"""สร้างไฟล์ Excel เปล่าพร้อมตาราง «Responses» สำหรับให้ Power Automate เพิ่มแถวคำตอบจาก Forms (หัวคอลัมน์ตรงกับชื่อคำถามจากอุปกรณ์จริงในระบบ)
ใช้: .venv\\Scripts\\python tools\\make_flow_workbook.py [ไฟล์ปลายทาง (ค่าเริ่ม FormsResponses.xlsx)]"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from shared.envfile import load_env  # noqa: E402

load_env(os.path.join(ROOT, ".env"))
from envstore import db as envdb, formsample  # noqa: E402

path = os.environ.get("ENV_DATABASE", os.path.join(ROOT, "envstore", "data", "envstore.db"))
if not os.path.isfile(path):
    sys.exit("ไม่พบฐานข้อมูล — รันในโฟลเดอร์ติดตั้งบนเซิร์ฟเวอร์ที่ใช้งานจริง")
out = sys.argv[1] if len(sys.argv) > 1 else "FormsResponses.xlsx"
with open(out, "wb") as f:
    f.write(formsample.workbook_template(envdb.connect(path)))
print("สร้างแล้ว:", out)
