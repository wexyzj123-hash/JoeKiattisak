#!/usr/bin/env python3
"""สร้างไฟล์ช่วยตั้งค่า Power Automate/SharePoint จากรายการอุปกรณ์ในฐานข้อมูล envstore (ไม่ต้องเปิดเว็บ)
ใช้: python tools/make_powerautomate.py [โฟลเดอร์ปลายทาง (ค่าเริ่มต้น powerautomate-out)]  — อ่านฐานข้อมูลจาก ENV_DATABASE หรือ envstore/data/envstore.db"""
import csv
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from shared.envfile import load_env  # noqa: E402

load_env(os.path.join(ROOT, ".env"))
from envstore import db as envdb, flowgen  # noqa: E402
from envstore.schema import ensure_schema  # noqa: E402


def main(dest: str) -> int:
    path = os.environ.get("ENV_DATABASE", os.path.join(ROOT, "envstore", "data", "envstore.db"))
    os.makedirs(os.path.dirname(path), exist_ok=True)
    con = envdb.connect(path)
    try:
        ensure_schema(con)
        os.makedirs(dest, exist_ok=True)
        with open(os.path.join(dest, "envstore-forms-to-sharepoint.flow.json"), "w", encoding="utf-8") as f:
            f.write(flowgen.definition_json(con))
        with open(os.path.join(dest, "powerautomate-mapping.csv"), "w", encoding="utf-8-sig", newline="") as f:
            csv.writer(f).writerows(flowgen.mapping_csv_rows(con))
    finally:
        con.close()
    print("สร้างไฟล์ที่", dest)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else "powerautomate-out"))
