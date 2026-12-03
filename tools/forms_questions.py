"""พิมพ์รายการคำถามสำหรับสร้าง Microsoft Forms จากรายการอุปกรณ์จริงในระบบ (ชื่อคำถามต้องตรงตามนี้เพื่อให้ระบบจับคอลัมน์ได้)
ใช้: .venv\\Scripts\\python tools\\forms_questions.py [ไฟล์ปลายทาง (ค่าเริ่ม forms-questions.txt)]   (ไฟล์เป็น UTF-8 เปิดด้วย Notepad)"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from shared.envfile import load_env  # noqa: E402

load_env(os.path.join(ROOT, ".env"))
from envstore import db as envdb, formsample, inspections  # noqa: E402,F401


def build(db) -> str:
    L = ["คำถามสำหรับ Microsoft Forms — ตรวจตู้อุปกรณ์ฉุกเฉิน", "ตั้งค่าฟอร์ม: ทุกคนที่มีลิงก์ตอบได้ (ไม่ต้องล็อกอิน) · ไม่เก็บชื่อ · ไม่จำกัดจำนวนครั้ง", "",
         "ส่วนที่ 1 — ผู้ตรวจและจุดตรวจ",
         "1. รหัสพนักงาน — ข้อความ (บังคับ)",
         "2. ชื่อ-นามสกุล — ข้อความ (บังคับ)",
         "3. ตู้ที่ตรวจ — ข้อความ (บังคับ)  [ใช้ลิงก์กรอกล่วงหน้าจาก QR ใส่ค่าให้]",
         "4. รหัสยืนยันจาก QR — ข้อความ (บังคับ)  [ใช้ลิงก์กรอกล่วงหน้าจาก QR ใส่ค่าให้]", "",
         "ส่วนที่ 2 — นับอุปกรณ์ในตู้ (ชื่อคำถามเป็น «ชื่อรายการ (หน่วย)» ชนิดตัวเลข ไม่เป็นทศนิยม ≥ 0; ถ้าไม่ใช่ของสิ้นเปลือง เพิ่มคำถามสภาพถัดลงมา)"]
    n = 5
    for r in db.execute("SELECT name_th, unit, consumable FROM items WHERE active=1 ORDER BY sort, id"):
        L.append(f"{n}. {r['name_th']} ({r['unit']}) — ตัวเลข (บังคับ)")
        n += 1
        if not r["consumable"]:
            L.append(f"{n}. สภาพ{r['name_th']} — ตัวเลือกเดียว: ปกติ / ชำรุด / ไม่มีในตู้ (บังคับ)")
            n += 1
    L += ["", "ส่วนที่ 3 — องค์ประกอบมาตรฐานของตู้",
          f"{n}. องค์ประกอบมาตรฐาน — ช่องทำเครื่องหมาย (เลือกได้หลายข้อ) ตัวเลือก: " + " / ".join(label for _, label in inspections.CHECKS),
          f"{n + 1}. หมายเหตุ — ข้อความยาว (ไม่บังคับ)",
          f"{n + 2}. ยืนยันว่าตรวจและนับจริงที่ตู้โดยข้าพเจ้า — ตัวเลือก: ยืนยัน (บังคับ)", "",
          "หมายเหตุ: ชื่อคำถามต้องตรงตามข้างบนทุกตัวอักษร ถ้าเพิ่ม/เปลี่ยนรายการอุปกรณ์ในระบบ ให้รันไฟล์นี้ใหม่แล้วแก้ฟอร์มตาม"]
    return "\n".join(L)


if __name__ == "__main__":
    path = os.environ.get("ENV_DATABASE", os.path.join(ROOT, "envstore", "data", "envstore.db"))
    if not os.path.isfile(path):
        sys.exit("ไม่พบฐานข้อมูล — รันในโฟลเดอร์ติดตั้งบนเซิร์ฟเวอร์ที่ใช้งานจริง")
    out = sys.argv[1] if len(sys.argv) > 1 else "forms-questions.txt"
    with open(out, "w", encoding="utf-8") as f:
        f.write(build(envdb.connect(path)))
    print("สร้างแล้ว:", out)
