"""ถ่ายฉากสาธิตแบบกระชับ (v3) — ภาพเดินตามเสียงพากย์ย่อหน้าต่อเนื่อง (z/<ฉาก>.wav)
แต่ละประโยคมีเวลาเริ่มในย่อหน้า (z/bounds.json) · ถ้าการกระทำบนจอช้ากว่าเสียง จะเลื่อนประโยคถัดไปออกไปเท่าที่จำเป็น (บันทึกเป็น marks)
ผลลัพธ์: clips4/<ฉาก>.mp4 + caps4.json {ฉาก: {dur, marks: {key: เวลาในคลิป}}}"""
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import scenes3 as S3  # noqa: E402  (ใช้ Shot / ตัวช่วย / ฉากมือถือจากชุดเดิม)
from playwright.sync_api import sync_playwright  # noqa: E402

B, EXE = S3.B, S3.EXE
S3.OUT = os.path.join(HERE, "clips4")
os.makedirs(S3.OUT, exist_ok=True)
CAPS = os.path.join(HERE, "caps4.json")
BZ = json.load(open(os.path.join(HERE, "z", "bounds.json")))


class Shot(S3.Shot):
    def __init__(self, b, name, desktop=True, user=None):
        super().__init__(b, name, desktop=desktop, user=user)
        self.bz = BZ[name]
        self.vstart, self.shift, self.marks = None, 0.0, {}

    def say(self, key):
        i = self.bz["keys"].index(key)
        now = self.rec_t()
        if self.vstart is None:
            self.vstart = now
        else:
            target = self.vstart + self.bz["starts"][i] + self.shift
            if now < target:
                self.d.wait(target - now)
                now = target
            else:
                self.shift += now - target
        self.marks[key] = round(now, 3)

    def stop(self):
        end = self.vstart + self.bz["dur"] + self.shift + 0.6
        left = end - self.rec_t()
        if left > 0:
            self.d.wait(left)
        mp4, dur, n = self.rec.stop()
        try:
            log = json.load(open(CAPS, encoding="utf-8"))
        except (OSError, ValueError):
            log = {}
        log[self.name] = {"dur": round(dur, 2), "marks": self.marks, "shift": round(self.shift, 2)}
        json.dump(log, open(CAPS, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        print(f"{self.name}: {dur:.1f}s (เสียง {self.bz['dur']:.1f}s · เลื่อน {self.shift:.1f}s) → {mp4}", flush=True)
        self.ctx.close()


def s_phone(b):
    steps = ["สแกน QR ที่เครื่อง → เปิดเช็คชีทของเครื่องนั้นทันที", "ยืนยันสถานะเครื่อง (เดิน / หยุด / PM)",
             "กรอกค่า → ระบบตัดสิน OK / NG ให้ทันที", "ค่าเกินเกณฑ์ → บังคับหมายเหตุ + ถ่ายรูปหลักฐาน",
             "ส่งผล → ไม่มีสัญญาณก็ส่งได้ ระบบส่งให้เองภายหลัง"]
    s = Shot(b, "phone", desktop=False, user="tech1")
    s.html["phone"] = S3.SL.phone(S3._qr_uri(f"{B}/e/{S3.TOKEN}"), S3.EQ, steps)
    pg, d = s.pg, s.d
    pg.goto(B + "/__demo/phone")
    pg.evaluate("window.__demo.cursor(true); window.__demo.move(1500, 700)")
    fl = pg.frame_locator("#ph")
    d.wait(0.6)
    s.start()
    pg.evaluate("__side(0)")
    s.say("p1")
    d.wait(1.2)
    pg.evaluate(f"document.getElementById('ph').src = '{B}/e/{S3.TOKEN}'")
    pg.wait_for_timeout(2300)
    pg.evaluate("__qr(false)")
    s.say("p2")
    pg.evaluate("__side(1)")
    d.click(fl.locator("[data-gate=go]"), after=0.9)
    pg.evaluate("__side(2)")
    d.type(fl.locator('[data-num][aria-label="Oil Pressure"]'), "2.1", delay=60)
    fl.locator('[data-num][aria-label="Oil Pressure"]').evaluate("e => e.blur()")
    s.say("p3")
    pg.evaluate("__side(3)")
    d.type(fl.locator('[data-num][aria-label="Discharge Pressure"]'), "7.9", delay=60)
    fl.locator('[data-num][aria-label="Discharge Pressure"]').evaluate("e => e.blur()")
    d.wait(0.9)
    rem = fl.locator("section.m-item.j-ng [data-remark]").first
    d.type(rem, "แรงดันสูงกว่าเกณฑ์ ตรวจวาล์วระบาย", delay=22)
    rem.evaluate("e => e.blur()")
    with pg.expect_file_chooser() as fc:
        d.click(fl.locator("section.m-item.j-ng [data-photo]").first, after=0.2)
    fc.value.set_files(os.path.join(S3.VID, "gauge.jpg"))
    d.wait(1.0)
    s.say("p4")
    for lab, v in (("Discharge Temp", "82"), ("Motor Current", "118")):
        d.type(fl.locator(f'[data-num][aria-label="{lab}"]'), v, delay=40)
        fl.locator(f'[data-num][aria-label="{lab}"]').evaluate("e => e.blur()")
    hr = fl.locator('[data-num][aria-label="Total Running Hour"]')
    prev = re.search(r"ครั้งก่อน: ([\d.,]+)", hr.locator("xpath=ancestor::section[1]").inner_text())
    d.type(hr, str(round(float(prev.group(1).replace(",", "")) + 11, 1)) if prev else "1", delay=40)
    hr.evaluate("e => e.blur()")
    for _ in range(3):
        okb = fl.locator('section.m-item:not(.j-ok) [data-set="OK"]').first
        if okb.count():
            d.click(okb, after=0.25)
    ch = fl.locator('[data-set="สะอาด"]')
    if ch.count():
        d.click(ch.first, after=0.25)
    for bb in fl.locator("[data-okval]").all():
        d.click(bb, after=0.2)
    pg.evaluate("__side(4)")
    d.click(fl.locator("#btnSubmit"), after=1.0)
    d.click(fl.locator(".sx"), after=0.2)
    fl.locator("#rcpt").wait_for(timeout=15000)
    s.stop()


def s_dash(b):
    s = Shot(b, "dash", user="sup1")
    pg, d = s.pg, s.d
    pg.goto(B + "/dashboard")
    pg.wait_for_load_state("networkidle")
    d.wait(1.0)
    s.start()
    d.step("2 · หัวหน้างาน: ภาพรวมทั้งโรงงาน")
    s.say("d1")
    d.wait(1.0)
    d.hl(pg.locator("#ov-today"))
    s.say("d2")
    d.hl(None)
    todo = pg.locator("#todo")
    d.box(todo)
    d.wait(0.4)
    d.hl(todo)
    s.stop()


def s_alert(b):
    aid = S3._last("SELECT id FROM cs_alerts WHERE alert_type<>'approval' AND title LIKE 'NG:%' ORDER BY id DESC LIMIT 1")
    s = Shot(b, "alert", user="sup1")
    pg, d = s.pg, s.d
    pg.goto(f"{B}/alerts/{aid}")
    pg.wait_for_load_state("networkidle")
    d.wait(0.8)
    s.start()
    d.step("3 · ค่าผิดปกติ → งานแก้ไข")
    s.say("a1")
    d.wait(0.8)
    d.hl(pg.locator(".card", has_text="รายละเอียด").first)
    s.say("a2")
    d.hl(None)
    d.click(pg.locator("button", has_text="รับทราบ").first, nav=True, after=0.8)
    sel = pg.locator("select").filter(has=pg.locator("option", has_text="ประเสริฐ")).first
    if sel.count():
        d.click(sel, after=0.2)
        sel.select_option(label=[o for o in sel.locator("option").all_inner_texts() if "ประเสริฐ" in o][0])
        d.wait(0.3)
        d.click(pg.locator("button", has_text="มอบหมาย").first, nav=True, after=0.7)
    d.click(pg.locator("button", has_text="สร้างงานแก้ไข").first, nav=True, after=0.8)
    s.stop()


def s_approve(b):
    sid = S3._last("SELECT id FROM cs_submissions ORDER BY id DESC LIMIT 1")
    s = Shot(b, "approve", user="sup1")
    pg, d = s.pg, s.d

    def to(text, off):
        pg.evaluate("([t,o]) => { const e = [...document.querySelectorAll('h2')].find(h => h.textContent.includes(t));"
                    " if (e) window.scrollTo({top: e.getBoundingClientRect().top + scrollY - o, behavior: 'smooth'}); }", [text, off])
        d.wait(1.0)

    pg.goto(f"{B}/submissions/{sid}")
    pg.wait_for_load_state("networkidle")
    d.wait(0.8)
    s.start()
    d.step("4 · อนุมัติ + รายงานประจำเดือน")
    tr = pg.locator("tr", has_text="Discharge Pressure").first
    s.say("r1")
    if tr.count():
        d.hl(tr)
    d.wait(1.3)
    d.hl(None)
    d.click(pg.locator("button", has_text="อนุมัติ").last, nav=True, after=0.4)
    s.say("r2")
    pg.goto(f"{B}/reports/monthly")
    pg.wait_for_load_state("networkidle")
    w = pg.evaluate("(() => { const r = [...document.querySelectorAll('table,.kpis')].map(e => e.getBoundingClientRect());"
                    " return Math.max(...r.map(x => x.right)) - Math.min(...r.map(x => x.left)); })()")
    pg.evaluate("z => { document.body.style.zoom = z; window.scrollTo(0, 0); }", round(min(1.9, 1500 / max(w, 600)), 2))
    d.step("")
    d.wait(0.5)
    d.hl(pg.locator(".kpis").first, pad=4)
    s.say("r3")
    d.hl(None)
    to("รอบตรวจรายวัน", 60)
    d.wait(1.2)
    to("หัวข้อที่พบ NG บ่อยที่สุด", 60)
    d.wait(1.0)
    pg.evaluate("window.scrollTo({top: 0, behavior: 'smooth'})")
    d.wait(0.9)
    exp = pg.locator("a", has_text="ดาวน์โหลด PDF").first
    if exp.count():
        d.hl(exp.locator("xpath=.."))
        d.point(exp)
    s.stop()


SCENES = {"phone": s_phone, "dash": s_dash, "alert": s_alert, "approve": s_approve}

if __name__ == "__main__":
    with sync_playwright() as p:
        b = p.chromium.launch(executable_path=EXE)
        for n in sys.argv[1:] or list(SCENES):
            SCENES[n](b)
        b.close()
