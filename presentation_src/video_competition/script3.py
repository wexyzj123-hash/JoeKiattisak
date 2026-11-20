"""บทวิดีโอประกวด v2 — เสียงพากย์ไทย (ElevenLabs) + ซับไทย + ซับอังกฤษ
แต่ละบรรทัด = (คำพากย์, ซับไทย, ซับอังกฤษ) · ฉากสาธิตผูกกับคำบรรยายบนจอ (key) ที่ scenes3.py เรียก d.cap(key)
ไม่มีส่วนพลังงาน"""
import hashlib
import os

HERE = os.path.dirname(os.path.abspath(__file__))
SLD = lambda n: os.path.join(HERE, "slides", f"v-{n}.png")   # video_slides.pdf (9 หน้า)


def key(t: str) -> str:
    return hashlib.sha1(t.encode("utf-8")).hexdigest()[:16]


# ── ฉากสาธิต: key คำบรรยาย (ไม่แสดงบนจอ ใช้จับเวลา) → (คำพากย์, ซับไทย, ซับอังกฤษ) ──
DEMO = {
    # 1 · ช่างตรวจที่หน้างาน
    "p1": ("เริ่มจากช่างที่หน้างาน เดินไปที่เครื่อง แล้วสแกน QR Code ที่ติดอยู่กับเครื่องจักร",
           "ช่างเดินไปที่เครื่อง แล้วสแกน QR Code ที่ติดอยู่กับเครื่องจักร",
           "At the machine, the technician scans the QR code on the equipment."),
    "p2": ("ระบบเปิดใบตรวจของเครื่องนั้นทันที ไม่ต้องค้นหาแบบฟอร์มเอง",
           "ระบบเปิดใบตรวจของเครื่องนั้นทันที ไม่ต้องค้นหาแบบฟอร์ม",
           "The right checksheet opens instantly. No searching for forms."),
    "p3": ("ยืนยันสถานะเครื่อง ก่อนเริ่มตรวจ",
           "ยืนยันสถานะเครื่องก่อนเริ่มตรวจ",
           "Confirm the machine status before starting."),
    "p4": ("จากนั้นกรอกค่าที่อ่านได้ ระบบเทียบกับเกณฑ์ให้ทันที",
           "กรอกค่าที่อ่านได้ ระบบเทียบกับเกณฑ์ให้ทันที",
           "Enter each reading. The system checks it against the limit immediately."),
    "p5": ("ค่าอยู่ในเกณฑ์ ระบบขึ้น OK",
           "ค่าอยู่ในเกณฑ์ → OK",
           "Within limits: OK."),
    "p6": ("แต่ถ้าแรงดันขึ้นไปถึง 7.9 บาร์ ซึ่งเกินเกณฑ์ 7.5 บาร์ ระบบขึ้น NG ทันที และบังคับให้ใส่หมายเหตุ พร้อมรูปถ่าย",
           "แรงดัน 7.9 bar เกินเกณฑ์ 7.5 bar → NG ทันที บังคับใส่หมายเหตุ + รูปถ่าย",
           "7.9 bar exceeds the 7.5 bar limit: NG at once, with a mandatory note and photo."),
    "p7": ("ถ่ายรูปหลักฐาน จากกล้องมือถือได้เลย",
           "ถ่ายรูปหลักฐานจากกล้องมือถือได้เลย",
           "Take photo evidence right from the phone camera."),
    "p8": ("หัวข้อที่เหลือ แตะเลือก OK หรือ NG ได้ในครั้งเดียว",
           "หัวข้อที่เหลือ แตะเลือก OK / NG ได้ในครั้งเดียว",
           "Remaining items take a single tap: OK or NG."),
    "p9": ("ตรวจครบแล้ว กดส่งผลตรวจ และดูสรุปอีกครั้งก่อนส่ง",
           "ตรวจครบ → กดส่งผลตรวจ ดูสรุปก่อนส่ง",
           "When done, submit and review the summary first."),
    "p10": ("ได้ใบรับทันที และถ้าจุดนั้นไม่มีสัญญาณ แอปจะเก็บผลไว้ในเครื่อง แล้วส่งให้เองเมื่อกลับมาออนไลน์",
            "ได้ใบรับทันที · ไม่มีสัญญาณ แอปเก็บไว้ในเครื่อง แล้วส่งให้เองเมื่อออนไลน์",
            "A receipt is issued instantly. Offline? The app stores it and sends it once back online."),
    # 2 · หัวหน้างาน
    "d1": ("ฝั่งหัวหน้างาน เปิดหน้าภาพรวม เห็นผลตรวจของทุกโรงงาน ทันทีที่ช่างกดส่ง",
           "หัวหน้างานเปิดหน้าภาพรวม เห็นผลตรวจทุกโรงงานทันทีที่ช่างกดส่ง",
           "Supervisors see results from every plant the moment they are submitted."),
    "d2": ("ตัวเลขสำคัญของวันนี้ ทั้งเครื่องที่ต้องตรวจ ตรวจแล้ว คุณภาพ และรายการที่ต้องแก้ไข",
           "ตัวเลขสำคัญวันนี้: ต้องตรวจ · ตรวจแล้ว · คุณภาพ · ต้องแก้ไข",
           "Today's key numbers: due, done, quality, and items to fix."),
    "d3": ("กดที่ตัวเลข เพื่อดูรายละเอียดต่อได้ทันที แยกตามโรงงานและพื้นที่",
           "กดที่ตัวเลข ดูรายละเอียดต่อได้ทันที แยกตามโรงงานและพื้นที่",
           "Click any number to drill down by plant and area."),
    "d4": ("ค่า NG ที่ช่างเพิ่งส่งเมื่อครู่ ขึ้นในรายการ ต้องจัดการตอนนี้ ทันที",
           "ค่า NG ที่เพิ่งส่ง ขึ้นในรายการ \"ต้องจัดการตอนนี้\" ทันที",
           "The NG just submitted appears under \"Act now\" immediately."),
    "d5": ("ทุกรายการบอกว่าถึงขั้นไหน ใครรับผิดชอบ และค้างมานานเท่าไร",
           "ทุกรายการบอกขั้นตอน · ผู้รับผิดชอบ · ค้างมานานเท่าไร",
           "Each item shows its stage, owner, and how long it has been open."),
    # 3 · แจ้งเตือน → งานแก้ไข
    "a1": ("ค่า NG ทุกครั้ง สร้างแจ้งเตือนอัตโนมัติ ส่งถึงหัวหน้างานทันที",
           "ค่า NG ทุกครั้ง สร้างแจ้งเตือนอัตโนมัติ ส่งถึงหัวหน้างานทันที",
           "Every NG creates an automatic alert to the supervisor."),
    "a2": ("เห็นค่าที่วัด เกณฑ์ และหมายเหตุของช่าง กดดูผลตรวจหรือกราฟได้",
           "เห็นค่าที่วัด เกณฑ์ หมายเหตุของช่าง · กดดูผลตรวจ / กราฟได้",
           "It shows the reading, the limit, and the technician's note, with links to the record and chart."),
    "a3": ("ติดตามเป็นขั้นตอน ตั้งแต่ใหม่ รับทราบ กำลังแก้ไข จนถึงปิดงาน",
           "ติดตามเป็นขั้น: ใหม่ → รับทราบ → กำลังแก้ไข → ปิดงาน",
           "Tracked step by step: new, acknowledged, in progress, closed."),
    "a4": ("หัวหน้างานกดรับทราบ ระบบบันทึกเวลา และผู้รับผิดชอบไว้",
           "หัวหน้างานกดรับทราบ ระบบบันทึกเวลาและผู้รับผิดชอบ",
           "The supervisor acknowledges; time and owner are recorded."),
    "a5": ("มอบหมายให้ช่างที่รับผิดชอบ งานขึ้นในรายการของช่างทันที",
           "มอบหมายให้ช่าง งานขึ้นในรายการของช่างทันที",
           "Assign it to a technician; it appears in their task list at once."),
    "a6": ("แล้วเปิดงานแก้ไข CAPA กำหนดวันเสร็จ แนบรูปก่อนและหลังแก้ไข และติดตามจนปิดงานได้จริง",
           "เปิดงานแก้ไข (CAPA) · กำหนดวันเสร็จ · รูปก่อน / หลัง · ติดตามจนปิดงาน",
           "Open a corrective action (CAPA) with a due date and before/after photos, tracked to closure."),
    # 4 · อนุมัติ + รายงานประจำเดือน
    "r1": ("หัวหน้างานตรวจผล เห็นค่า NG พร้อมรูปหลักฐานจากหน้างาน",
           "หัวหน้างานตรวจผล เห็นค่า NG พร้อมรูปหลักฐานจากหน้างาน",
           "The supervisor reviews the record, with the NG and its photo evidence."),
    "r2": ("จากนั้นกดอนุมัติ ถือเป็นการลงชื่อในระบบ แล้วไปใบถัดไปได้ทันที",
           "กดอนุมัติ = ลงชื่ออิเล็กทรอนิกส์ แล้วไปใบถัดไปทันที",
           "Approving is an electronic sign-off; the next record opens automatically."),
    "r3": ("ทุกสิ้นเดือน เปิดรายงานประจำเดือนได้ทันที ไม่ต้องรวบรวมเอกสารเอง",
           "สิ้นเดือน เปิดรายงานประจำเดือนได้ทันที ไม่ต้องรวบรวมเอกสาร",
           "At month end, the monthly report is ready. No manual compiling."),
    "r4": ("หน้าแรกสรุปทั้งเดือน ทั้งการตรวจตรงเวลา จำนวนผลตรวจ หัวข้อที่ผ่านเกณฑ์ แจ้งเตือน และงานแก้ไข",
           "สรุปทั้งเดือน: ตรวจตรงเวลา · ผลตรวจ · หัวข้อผ่านเกณฑ์ · แจ้งเตือน · CAPA",
           "One summary for the month: on-time rate, records, pass rate, alerts, and CAPA."),
    "r5": ("แยกตามโรงงานและพื้นที่ เห็นทันทีว่าจุดไหนต้องเร่ง",
           "แยกตามโรงงานและพื้นที่ เห็นทันทีว่าจุดไหนต้องเร่ง",
           "Broken down by plant and area, so gaps stand out."),
    "r6": ("กราฟรอบตรวจรายวัน และหัวข้อที่พบ NG บ่อยที่สุด ช่วยวางแผนบำรุงรักษาล่วงหน้า",
           "กราฟรอบตรวจรายวัน · หัวข้อที่พบ NG บ่อยที่สุด → วางแผนบำรุงรักษาล่วงหน้า",
           "Daily rounds and the most frequent NG items help plan maintenance ahead."),
    "r7": ("ท้ายรายงานมีสถานะงานแก้ไข และรายชื่อผู้ตรวจ ใช้เป็นหลักฐานตรวจประเมิน ISO ได้",
           "สถานะงานแก้ไข · ผู้ตรวจ → หลักฐานตรวจประเมิน ISO",
           "CAPA status and inspectors are listed, ready as ISO audit evidence."),
    "r8": ("และดาวน์โหลดเป็น PDF หรือ Excel ได้ในคลิกเดียว",
           "ดาวน์โหลดเป็น PDF หรือ Excel ได้ในคลิกเดียว",
           "Download as PDF or Excel in one click."),
}

# ── ฉาก: ("slide", id, ภาพ, [(พากย์, ซับไทย, ซับอังกฤษ)]) · ("clip", ชื่อคลิป) ──
SCENES = [
    ("slide", "title", SLD(1), [
        ("สวัสดีครับ ขอนำเสนอ อีเช็คชีต ระบบตรวจเช็คเครื่องจักรแบบดิจิทัล",
         "สวัสดีครับ ขอนำเสนอ E-Checksheet ระบบตรวจเช็คเครื่องจักรแบบดิจิทัล",
         "Hello. This is E-Checksheet, a digital machine inspection system."),
        ("วิดีโอนี้จะสาธิตการใช้งาน ข้อดีของระบบ การประเมินความเสี่ยง และเหตุผลที่เลือกพัฒนาเป็น Web App",
         "สาธิตการใช้งาน · ข้อดีของระบบ · ประเมินความเสี่ยง · ทำไมเลือก Web App",
         "A live demo, the benefits, our risk assessment, and why we built a web app."),
    ]),
    ("slide", "problem", SLD(2), [
        ("งานตรวจเช็คเครื่องจักรเกิดขึ้นทุกวัน แต่การตรวจแบบเดิม ต้องจดด้วยมือ แล้วคีย์ข้อมูลซ้ำ",
         "การตรวจแบบเดิม: จดด้วยมือ แล้วคีย์ข้อมูลซ้ำ",
         "Inspections happen every day, but on paper, then typed in again."),
        ("รู้ว่าขาดตรวจเมื่อสายไปแล้ว และค่าผิดปกติ ไม่มีใครเห็นทันที",
         "รู้ว่าขาดตรวจเมื่อสายไปแล้ว · ค่าผิดปกติไม่มีใครเห็นทันที",
         "Missed checks are found too late, and abnormal readings go unseen."),
    ]),
    ("slide", "demo", SLD(3), [
        ("มาดูการใช้งานจริงกันครับ หนึ่งรอบการตรวจ ตั้งแต่หน้างาน จนถึงรายงานประจำเดือน",
         "มาดูการใช้งานจริง: หนึ่งรอบการตรวจ ตั้งแต่หน้างาน ถึงรายงานประจำเดือน",
         "Let's see one full cycle, from the shop floor to the monthly report."),
    ]),
    ("clip", "phone"), ("clip", "dash"), ("clip", "alert"), ("clip", "approve"),
    ("slide", "app", SLD(4), [
        ("สำหรับจุดตรวจที่ไม่มีสัญญาณ ช่างใช้แอป E-Check บนมือถือ",
         "จุดตรวจที่ไม่มีสัญญาณ ใช้แอป E-Check บนมือถือ",
         "Where there is no signal, technicians use the E-Check mobile app."),
        ("งานและแบบฟอร์มเก็บไว้ในเครื่อง สแกน QR ด้วยกล้องได้ทันที และส่งผลให้เองเมื่อกลับมามีสัญญาณ",
         "งานและแบบฟอร์มอยู่ในเครื่อง · สแกน QR ด้วยกล้อง · ส่งผลเองเมื่อมีสัญญาณ",
         "Tasks and forms live on the device, QR scanning works offline, and results sync later."),
    ]),
    ("slide", "benefit", SLD(5), [
        ("ข้อดีของระบบ คือข้อมูลถูกต้อง ไม่ต้องคีย์ซ้ำ และรู้ปัญหาภายในไม่กี่นาที",
         "ข้อมูลถูกต้อง ไม่ต้องคีย์ซ้ำ · รู้ปัญหาภายในไม่กี่นาที",
         "The benefits: accurate data, no re-typing, problems known within minutes."),
        ("งานแก้ไขถูกติดตามจนปิดได้จริง รายงานพร้อมใช้ และมีหลักฐานพร้อมตรวจ ISO",
         "ติดตามงานแก้ไขจนปิด · รายงานพร้อมใช้ · หลักฐานพร้อมตรวจ ISO",
         "Fixes are tracked to closure, reports are ready, and evidence is audit-ready."),
    ]),
    ("slide", "risk", SLD(6), [
        ("ด้านความเสี่ยงในการใช้งาน เราประเมินไว้แปดเรื่อง",
         "ประเมินความเสี่ยงด้านการใช้งาน 8 เรื่อง",
         "We assessed eight usage risks."),
        ("ความเสี่ยงสูงสุด คือเซิร์ฟเวอร์ขัดข้อง และจุดตรวจไม่มีสัญญาณ ซึ่งรองรับด้วยแอปที่ตรวจต่อได้ แล้วส่งผลภายหลัง พร้อมสำรองข้อมูลอัตโนมัติ",
         "สูงสุด: เซิร์ฟเวอร์ขัดข้อง · ไม่มีสัญญาณ → แอปตรวจต่อได้ ส่งภายหลัง · สำรองข้อมูลอัตโนมัติ",
         "The highest, server outage and no signal, are covered by offline inspection and automatic backups."),
        ("การกรอกผิดเครื่อง หรือไม่ได้ตรวจจริง ป้องกันด้วยการสแกน QR รูปถ่าย และการบันทึกเวลาทุกครั้ง",
         "กรอกผิดเครื่อง / ไม่ได้ตรวจจริง → สแกน QR · รูปถ่าย · บันทึกเวลา",
         "Wrong machine or skipped checks are prevented by QR scans, photos, and timestamps."),
        ("ถ้ามือถือหาย ผู้ดูแลยกเลิกสิทธิ์ของเครื่องนั้นได้ทันที",
         "มือถือหาย → ผู้ดูแลยกเลิกสิทธิ์เครื่องนั้นได้ทันที",
         "A lost phone can be revoked instantly by the admin."),
        ("ความเสี่ยงที่ยังเหลือ คือการพึ่งพาผู้พัฒนา ซึ่งลดด้วยคู่มือ และการทดสอบอัตโนมัติทุกเวอร์ชัน",
         "ความเสี่ยงที่เหลือ: พึ่งพาผู้พัฒนา → คู่มือ + ทดสอบอัตโนมัติทุกเวอร์ชัน",
         "The remaining risk, reliance on one developer, is reduced by manuals and automated tests."),
    ]),
    ("slide", "webapp", SLD(7), [
        ("ทำไมจึงเลือกพัฒนาเป็น Web App",
         "ทำไมเลือกพัฒนาเป็น Web App",
         "Why a web app?"),
        ("เพราะเปิดผ่านเบราว์เซอร์ได้ทุกเครื่อง ไม่ต้องติดตั้งโปรแกรม และอัปเดตที่เซิร์ฟเวอร์เครื่องเดียว",
         "เปิดผ่านเบราว์เซอร์ได้ทุกเครื่อง · อัปเดตที่เซิร์ฟเวอร์เครื่องเดียว",
         "It runs in any browser with nothing to install, and updates in one place."),
        ("ข้อมูลอยู่ในเครือข่ายของโรงงาน เชื่อมกับ SCADA และระบบแจ้งซ่อมได้โดยตรง และไม่มีค่าไลเซนส์รายผู้ใช้",
         "ข้อมูลอยู่ในโรงงาน · เชื่อม SCADA และ UT-CMMS · ไม่มีค่าไลเซนส์รายผู้ใช้",
         "Data stays on the plant network, links directly to SCADA and CMMS, with no per-user licenses."),
    ]),
    ("slide", "o365", SLD(8), [
        ("แล้วทำไมไม่ใช้ Microsoft 365",
         "แล้วทำไมไม่ใช้ Microsoft 365",
         "So why not Microsoft 365?"),
        ("Microsoft 365 เป็นบริการคลาวด์ ต้องต่ออินเทอร์เน็ต ซึ่งพื้นที่ผลิตของเราไม่มี",
         "M365 เป็นบริการคลาวด์ ต้องต่ออินเทอร์เน็ต ซึ่งพื้นที่ผลิตไม่มี",
         "It is a cloud service that needs internet, which our production areas lack."),
        ("ส่วนการยืนยันด้วย QR การตัดสิน OK หรือ NG และการดึงค่าจาก SCADA ต้องพัฒนาเพิ่ม และใช้ไลเซนส์เพิ่ม",
         "ยืนยันด้วย QR · ตัดสิน OK / NG · ดึงค่า SCADA → ต้องพัฒนาและใช้ไลเซนส์เพิ่ม",
         "QR verification, OK/NG judgement, and SCADA data would need extra development and licenses."),
        ("อย่างไรก็ตาม เรายังใช้ร่วมกันได้ ทั้งส่งออก Excel และแจ้งเตือนผ่าน Teams และอีเมล",
         "ยังใช้ร่วมกันได้: ส่งออก Excel · แจ้งเตือนผ่าน Teams และอีเมล",
         "Still, they work together: Excel exports and alerts via Teams and email."),
    ]),
    ("slide", "closing", SLD(9), [
        ("สรุปแล้ว อีเช็คชีต ช่วยให้ตรวจครบ รู้เร็ว แก้ไขได้จริง และใช้ได้ทุกที่ในโรงงาน",
         "E-Checksheet: ตรวจครบ · รู้เร็ว · แก้ไขได้จริง · ใช้ได้ทุกที่ในโรงงาน",
         "E-Checksheet: complete checks, fast answers, real fixes, anywhere in the plant."),
        ("ขอบคุณครับ", "ขอบคุณครับ", "Thank you."),
    ]),
]

DEMO_ORDER = {"phone": [f"p{i}" for i in range(1, 11)], "dash": [f"d{i}" for i in range(1, 6)],
              "alert": [f"a{i}" for i in range(1, 7)], "approve": [f"r{i}" for i in range(1, 9)]}


def all_lines():
    out = []
    for sc in SCENES:
        if sc[0] == "slide":
            out += [l[0] for l in sc[3]]
        else:
            out += [DEMO[k][0] for k in DEMO_ORDER[sc[1]]]
    return out


if __name__ == "__main__":
    L = all_lines()
    print(len(L), "lines ·", sum(len(x) for x in L), "chars")
