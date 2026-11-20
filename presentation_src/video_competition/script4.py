"""บทวิดีโอประกวด v3 — กระชับไม่เกิน 3 นาที · พากย์เป็นย่อหน้าต่อเนื่องทีละฉาก (ไม่ตัดเป็นท่อน)
แต่ละฉาก = รายการประโยค (key, ซับไทย, ซับอังกฤษ, คำพากย์) — คำพากย์ทั้งฉากถูกรวมเป็นย่อหน้าเดียวตอนสร้างเสียง
key ของประโยคในฉากสาธิต = จังหวะที่ scenes4.py ทำภาพให้ตรงกับเสียง"""
import hashlib
import os

HERE = os.path.dirname(os.path.abspath(__file__))
SLD = lambda n: os.path.join(HERE, "slides", f"v-{n}.png")


def key(t: str) -> str:
    return hashlib.sha1(t.encode("utf-8")).hexdigest()[:16]


# (ชนิด, id, ภาพ/คลิป, [(key, พากย์, ซับไทย, ซับอังกฤษ)])
SCENES = [
    ("slide", "title", SLD(1), [
        ("t1", "สวัสดีครับ ขอนำเสนอ อีเช็คชีต ระบบตรวจเช็คเครื่องจักรแบบดิจิทัล ที่เปลี่ยนใบตรวจกระดาษ ให้เป็นข้อมูลที่ใช้ตัดสินใจได้ทันที",
         "ขอนำเสนอ E-Checksheet ระบบตรวจเช็คเครื่องจักรแบบดิจิทัล", "Introducing E-Checksheet, a digital machine inspection system."),
    ]),
    ("slide", "problem", SLD(2), [
        ("b1", "เดิมเราจดผลตรวจด้วยมือ แล้วคีย์ข้อมูลซ้ำ รู้ว่าขาดตรวจก็สายไปแล้ว และค่าผิดปกติ ก็ไม่มีใครเห็นทันที",
         "เดิม: จดด้วยมือ คีย์ซ้ำ · รู้ว่าขาดตรวจเมื่อสาย · ค่าผิดปกติไม่มีใครเห็น",
         "Before: paper and re-typing, missed checks found late, abnormal readings unseen."),
    ]),
    ("clip", "phone", None, [
        ("p1", "วันนี้ ที่หน้างาน ช่างสแกน QR Code ที่เครื่อง ระบบเปิดใบตรวจของเครื่องนั้นให้ทันที",
         "ช่างสแกน QR ที่เครื่อง ระบบเปิดใบตรวจของเครื่องนั้นทันที", "The technician scans the machine's QR code; its checksheet opens instantly."),
        ("p2", "ยืนยันสถานะเครื่อง แล้วกรอกค่าที่อ่านได้ ระบบเทียบกับเกณฑ์ให้เอง",
         "ยืนยันสถานะเครื่อง · กรอกค่า ระบบเทียบเกณฑ์ให้เอง", "Confirm the status, enter readings, and the system checks each limit."),
        ("p3", "ถ้าค่าเกินเกณฑ์ ระบบขึ้น NG ทันที และบังคับให้ใส่หมายเหตุ พร้อมถ่ายรูปเป็นหลักฐาน",
         "เกินเกณฑ์ → NG ทันที บังคับใส่หมายเหตุ + ถ่ายรูปหลักฐาน", "Out of limit: NG at once, with a required note and photo evidence."),
        ("p4", "หัวข้อที่เหลือ แตะเลือกได้ในครั้งเดียว แล้วกดส่ง ถึงจุดนั้นจะไม่มีสัญญาณ แอปก็ส่งผลให้เองเมื่อกลับมาออนไลน์",
         "แตะเลือกหัวข้อที่เหลือ แล้วกดส่ง · ไม่มีสัญญาณ แอปส่งให้เองภายหลัง", "Tap the rest and submit. No signal? The app sends it later."),
    ]),
    ("clip", "dash", None, [
        ("d1", "ฝั่งหัวหน้างาน เห็นผลตรวจของทุกโรงงานในหน้าเดียว ทันทีที่ช่างกดส่ง",
         "หัวหน้างานเห็นผลตรวจทุกโรงงานในหน้าเดียว ทันทีที่ส่ง", "Supervisors see every plant on one screen, the moment results arrive."),
        ("d2", "และค่า NG เมื่อครู่ ก็ขึ้นในรายการที่ต้องจัดการทันที",
         "ค่า NG เมื่อครู่ ขึ้นในรายการ \"ต้องจัดการตอนนี้\" ทันที", "The NG just submitted appears under \"Act now\"."),
    ]),
    ("clip", "alert", None, [
        ("a1", "ทุกค่า NG สร้างแจ้งเตือนอัตโนมัติ ส่งถึงหัวหน้างาน",
         "ทุกค่า NG สร้างแจ้งเตือนอัตโนมัติถึงหัวหน้างาน", "Every NG raises an automatic alert to the supervisor."),
        ("a2", "หัวหน้ากดรับทราบ มอบหมายให้ช่าง แล้วเปิดงานแก้ไข CAPA เพื่อติดตามจนปิดงานได้จริง",
         "รับทราบ → มอบหมายช่าง → เปิดงานแก้ไข (CAPA) ติดตามจนปิดงาน",
         "Acknowledge, assign a technician, and open a CAPA tracked to closure."),
    ]),
    ("clip", "approve", None, [
        ("r1", "เมื่อตรวจผลแล้ว กดอนุมัติ ซึ่งถือเป็นการลงชื่อในระบบ",
         "ตรวจผลแล้วกดอนุมัติ = ลงชื่ออิเล็กทรอนิกส์", "Approval is an electronic sign-off."),
        ("r2", "พอสิ้นเดือน ก็เปิดรายงานประจำเดือนได้ทันที เห็นการตรวจตรงเวลา คุณภาพ และงานแก้ไขของทั้งเดือน",
         "รายงานประจำเดือน: ตรวจตรงเวลา · คุณภาพ · งานแก้ไข ของทั้งเดือน",
         "The monthly report is ready: on-time rate, quality, and CAPA for the month."),
        ("r3", "พร้อมกราฟรายวัน หัวข้อที่พบ NG บ่อย และดาวน์โหลดเป็น PDF หรือ Excel ได้ในคลิกเดียว",
         "กราฟรายวัน · NG ที่พบบ่อย · ดาวน์โหลด PDF / Excel ในคลิกเดียว",
         "Daily charts, top NG items, and one-click PDF or Excel."),
    ]),
    ("slide", "benefit", SLD(5), [
        ("e1", "ผลที่ได้ คือข้อมูลถูกต้อง ไม่ต้องคีย์ซ้ำ รู้ปัญหาภายในไม่กี่นาที และมีหลักฐานพร้อมตรวจ ISO",
         "ข้อมูลถูกต้อง ไม่คีย์ซ้ำ · รู้ปัญหาในไม่กี่นาที · หลักฐานพร้อมตรวจ ISO",
         "Accurate data, no re-typing, problems known in minutes, audit-ready evidence."),
    ]),
    ("slide", "risk", SLD(6), [
        ("k1", "ด้านความเสี่ยงในการใช้งาน เราประเมินไว้แปดเรื่อง",
         "ประเมินความเสี่ยงด้านการใช้งาน 8 เรื่อง", "We assessed eight usage risks."),
        ("k2", "ความเสี่ยงหลัก คือเซิร์ฟเวอร์ขัดข้อง และจุดที่ไม่มีสัญญาณ ซึ่งรองรับด้วยแอปที่ตรวจต่อได้ แล้วส่งผลภายหลัง",
         "ระบบล่ม · ไม่มีสัญญาณ → แอปตรวจต่อได้ แล้วส่งภายหลัง", "Outages and no signal are covered by offline inspection that syncs later."),
        ("k3", "ส่วนการตรวจไม่จริง ป้องกันด้วย QR รูปถ่าย และเวลาที่บันทึกทุกครั้ง",
         "ตรวจไม่จริง → QR · รูปถ่าย · บันทึกเวลาทุกครั้ง", "Fake checks are prevented by QR, photos, and timestamps."),
    ]),
    ("slide", "webapp", SLD(7), [
        ("w1", "เราเลือกพัฒนาเป็น Web App เพราะเปิดได้ทุกเครื่อง โดยไม่ต้องติดตั้ง อัปเดตที่เดียว ข้อมูลอยู่ในโรงงาน และไม่มีค่าไลเซนส์รายผู้ใช้",
         "Web App: เปิดได้ทุกเครื่อง · อัปเดตที่เดียว · ข้อมูลอยู่ในโรงงาน · ไม่มีค่าไลเซนส์",
         "A web app: any device, one update point, data stays on-site, no per-user licenses."),
    ]),
    ("slide", "o365", SLD(8), [
        ("m1", "ส่วน Microsoft 365 ต้องใช้อินเทอร์เน็ต ซึ่งพื้นที่ผลิตไม่มี และงานอย่างการสแกน QR หรือดึงค่าจาก SCADA ก็ต้องพัฒนาเพิ่ม",
         "M365 ต้องใช้อินเทอร์เน็ต · สแกน QR / ดึงค่า SCADA ต้องพัฒนาเพิ่ม",
         "Microsoft 365 needs internet, and QR checks or SCADA data need extra development."),
        ("m2", "แต่เรายังใช้ร่วมกันได้ ผ่าน Excel และ Teams",
         "แต่ยังใช้ร่วมกันได้ ผ่าน Excel และ Teams", "Yet both work together through Excel and Teams."),
    ]),
    ("slide", "closing", SLD(9), [
        ("c1", "อีเช็คชีต ตรวจครบ รู้เร็ว แก้ไขได้จริง ขอบคุณครับ",
         "E-Checksheet: ตรวจครบ · รู้เร็ว · แก้ไขได้จริง · ขอบคุณครับ", "E-Checksheet: complete, fast, and fixed for real. Thank you."),
    ]),
]


def paragraph(sc):
    """คำพากย์ทั้งฉากเป็นย่อหน้าเดียว (เว้นวรรคระหว่างประโยค ให้หายใจตามธรรมชาติ)"""
    return " ".join(s[1] for s in sc[3])


if __name__ == "__main__":
    tot = 0
    for sc in SCENES:
        p = paragraph(sc)
        tot += len(p)
        print(sc[1], len(p))
    print("chars", tot, "≈", round(tot / 11.5), "s speech")
