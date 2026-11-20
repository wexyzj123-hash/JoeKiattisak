"""ถ่ายทำแต่ละฉากจากระบบจริง (พอร์ต 5200) → clips/<ฉาก>.mp4 + caps.json (เวลาคำบรรยายของแต่ละฉาก สำหรับทำซับไตเติล)
ใช้: python scenes.py [ชื่อฉาก ...]"""
import base64
import io
import json
import os
import re
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "vid"))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from playwright.sync_api import sync_playwright  # noqa: E402

import slides as SL  # noqa: E402
import voice_lines as VL  # noqa: E402
from rec import B, EXE, NOBRIEF, OVERLAY, Demo, Rec  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
VID = os.path.join(os.path.dirname(HERE), "vid")
OUT = os.path.join(HERE, "clips")
CAPS = os.path.join(HERE, "caps3.json")
os.makedirs(OUT, exist_ok=True)
VOICE = os.environ.get("VOICE_DIR", "voice")
DUR = json.load(open(os.path.join(HERE, VOICE, "durations.json")))
GAP = 0.5          # เว้นจังหวะระหว่างประโยคพากย์ (เหมือนคนพูด)
TOKEN, EQ = "uf9CbZd1aU7d", "SCT0002"


def caplog():
    try:
        return json.load(open(CAPS, encoding="utf-8"))
    except (OSError, ValueError):
        return {}


class Shot:
    """หนึ่งฉาก: เปิดหน้า → บันทึก → เก็บเวลาคำบรรยาย"""

    def __init__(self, b, name, desktop=True, user=None):
        self.name = name
        vp = {"width": 1600, "height": 900} if desktop else {"width": 1920, "height": 1080}
        self.ctx = b.new_context(viewport=vp, device_scale_factor=1.2 if desktop else 1, locale="th-TH")
        self.ctx.add_init_script(NOBRIEF)
        self.ctx.add_init_script(OVERLAY)
        self.ctx.add_init_script("document.addEventListener('DOMContentLoaded',()=>{const s=document.createElement('style');s.textContent='#__cap{display:none!important}';document.documentElement.appendChild(s)})")
        self.ctx.route(re.compile(r".*/__demo/.*"), self._slide)
        self.html = {}
        if desktop:   # จอคอม (1.2×): ตัวอักษรคำบรรยายเท่ากับฉากมือถือ
            self.ctx.add_init_script("document.addEventListener('DOMContentLoaded',()=>{const s=document.createElement('style');"
                                     "s.textContent='#__cap{font-size:26px!important;max-width:1500px!important}#__step{font-size:21px!important}';"
                                     "document.documentElement.appendChild(s)})")
        self.pg = self.ctx.new_page()
        self.d = Demo(self.pg)
        self.caps = []
        self.voice = []          # [เวลาในคลิป, key ไฟล์เสียง]
        self.voice_end = 0.0
        if user:
            self.pg.goto(B + "/login")
            self.pg.fill("input[name=username]", user)
            self.pg.fill("input[name=password]", "Demo#1234")
            with self.pg.expect_navigation():
                self.pg.click("button[type=submit]")
            self.pg.evaluate("sessionStorage.removeItem('__demo_ov')")
        orig = self.d.cap

        def cap(html, hold=0):
            say = VL.SAY.get(html)
            if say:              # ประโยคก่อนหน้ายังพูดไม่จบ → รอให้จบก่อน แล้วค่อยขึ้นคำบรรยายใหม่พร้อมเสียง
                self.wait_voice()
            self.caps.append([round(self.rec_t(), 2), re.sub(r"<[^>]+>", "", html or "")])
            orig(html, 0)
            if say:
                self.speak(say)
            if hold:
                self.d.wait(hold)
        self.d.cap = cap

    def speak(self, text):
        k = VL.key(text)
        t = self.rec_t()
        self.voice.append([round(t, 3), k])
        self.voice_end = t + DUR[k]

    def wait_voice(self, extra=GAP):
        left = self.voice_end + extra - self.rec_t()
        if left > 0:
            self.d.wait(left)

    def _slide(self, route):
        name = route.request.url.rsplit("/", 1)[-1]
        route.fulfill(status=200, content_type="text/html; charset=utf-8", body=self.html[name])

    def rec_t(self):
        import time
        return time.time() - self.rec.t0 if getattr(self, "rec", None) else 0.0

    def start(self):
        self.rec = Rec(self.pg, self.name, OUT)
        self.rec.start()

    def stop(self):
        self.wait_voice(0.7)
        mp4, dur, n = self.rec.stop()
        log = caplog()
        log[self.name] = {"dur": round(dur, 2), "caps": self.caps, "voice": self.voice}
        json.dump(log, open(CAPS, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        print(f"{self.name}: {dur:.1f}s {n} frames → {mp4}", flush=True)
        self.ctx.close()


def slide_scene(b, name, html, hold):
    s = Shot(b, name, desktop=False)
    s.html[name] = html
    s.start()
    s.pg.goto(B + "/__demo/" + name)
    s.pg.evaluate("window.__demo.cursor(false)")
    s.d.wait(0.8)
    for line in VL.SLIDE_SAY.get(name, []):     # พากย์ต่อกันทีละประโยค
        s.wait_voice()
        s.speak(line)
    s.wait_voice(0)
    rest = hold - s.rec_t()
    if rest > 0:
        s.d.wait(rest)
    s.stop()


# ───────────────────────── ฉาก ─────────────────────────

def s_title(b):
    slide_scene(b, "title", SL.title(), 8.5)


def s_problem(b):
    slide_scene(b, "problem", SL.problem(), 13.5)


def s_compare(b):
    slide_scene(b, "compare", SL.compare(), 1.2 + 8 * 0.9 + 21)


def s_benefits(b):
    slide_scene(b, "benefits", SL.benefits(), 13.5)


def s_closing(b):
    slide_scene(b, "closing", SL.closing(), 7)


def _qr_uri(text):
    import qrcode
    im = qrcode.make(text, border=1)
    buf = io.BytesIO()
    im.save(buf, format="PNG")
    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()


def s_phone(b):
    steps = ["สแกน QR ที่เครื่อง → เปิดเช็คชีทของเครื่องนั้นทันที", "ยืนยันสถานะเครื่อง (เดิน / หยุด / PM)",
             "กรอกค่า → ระบบตัดสิน OK / NG ให้ทันที", "ค่าเกินเกณฑ์ → บังคับหมายเหตุ + ถ่ายรูปหลักฐาน",
             "ส่งผล → ไม่มีสัญญาณก็ส่งได้ ระบบส่งให้เองภายหลัง"]
    s = Shot(b, "phone", desktop=False, user="tech1")
    s.html["phone"] = SL.phone(_qr_uri(f"{B}/e/{TOKEN}"), EQ, steps)
    pg, d = s.pg, s.d
    pg.goto(B + "/__demo/phone")
    pg.add_style_tag(content="#__cap{left:120px!important;transform:none!important;max-width:980px!important;text-align:left!important;bottom:56px!important}"
                              "#__cap.hide{transform:translateY(12px)!important}")
    pg.evaluate("window.__demo.cursor(true); window.__demo.move(1500, 700)")
    fl = pg.frame_locator("#ph")
    d.wait(0.6)
    s.start()
    pg.evaluate("__side(0)")
    d.cap("ช่างเดินไปที่เครื่อง แล้ว<b>สแกน QR</b> ที่ติดเครื่องจักร", 3.2)
    pg.evaluate(f"document.getElementById('ph').src = '{B}/e/{TOKEN}'")
    pg.wait_for_timeout(2600)
    pg.evaluate("__qr(false)")
    d.cap("เปิดเช็คชีทของ<b>เครื่องนั้น</b>ทันที — ไม่ต้องค้นหาแบบฟอร์ม", 2.6)
    pg.evaluate("__side(1)")
    d.cap("ยืนยันสถานะเครื่องก่อนเริ่มตรวจ", 0.6)
    d.click(fl.locator("[data-gate=go]"), after=1.6)
    pg.evaluate("__side(2)")
    d.cap("กรอกค่าที่อ่านได้ — ระบบเทียบเกณฑ์ให้ทันที", 0.4)
    d.type(fl.locator('[data-num][aria-label="Oil Pressure"]'), "2.1")
    fl.locator('[data-num][aria-label="Oil Pressure"]').evaluate("e => e.blur()")
    d.wait(1.4)
    d.cap("อยู่ในเกณฑ์ → <b style='color:#34d399'>OK</b> สีเขียว", 1.6)
    pg.evaluate("__side(3)")
    d.type(fl.locator('[data-num][aria-label="Discharge Pressure"]'), "7.9")
    fl.locator('[data-num][aria-label="Discharge Pressure"]').evaluate("e => e.blur()")
    d.wait(0.8)
    d.cap("เกินเกณฑ์ 7.5 bar → ขึ้น <b style='color:#f87171'>NG</b> ทันที พร้อมบังคับหมายเหตุ + รูป", 2.6)
    rem = fl.locator("section.m-item.j-ng [data-remark]").first
    d.type(rem, "แรงดันสูงกว่าเกณฑ์ ตรวจสอบวาล์วระบาย", delay=45)
    rem.evaluate("e => e.blur()")
    d.wait(0.5)
    d.cap("ถ่ายรูปหลักฐานจากกล้องมือถือได้เลย", 0.3)
    with pg.expect_file_chooser() as fc:
        d.click(fl.locator("section.m-item.j-ng [data-photo]").first, after=0.2)
    fc.value.set_files(os.path.join(VID, "gauge.jpg"))
    d.wait(1.8)
    d.cap("กรอกหัวข้อที่เหลือ — กดเลือก OK / NG ได้ด้วยนิ้วเดียว", 0.3)
    for lab, v in (("Discharge Temp", "82"), ("Motor Current", "118")):
        d.type(fl.locator(f'[data-num][aria-label="{lab}"]'), v, delay=60)
        fl.locator(f'[data-num][aria-label="{lab}"]').evaluate("e => e.blur()")
        d.wait(0.4)
    hr = fl.locator('[data-num][aria-label="Total Running Hour"]')
    prev = re.search(r"ครั้งก่อน: ([\d.,]+)", hr.locator("xpath=ancestor::section[1]").inner_text())
    d.type(hr, str(round(float(prev.group(1).replace(",", "")) + 11, 1)) if prev else "1", delay=60)
    hr.evaluate("e => e.blur()")
    d.wait(0.5)
    for k in range(3):
        okb = fl.locator('section.m-item:not(.j-ok) [data-set="OK"]').first
        if okb.count():
            d.click(okb, after=0.5)
    ch = fl.locator('[data-set="สะอาด"]')
    if ch.count():
        d.click(ch.first, after=0.6)
    for bb in fl.locator("[data-okval]").all():
        d.click(bb, after=0.4)
    pg.evaluate("__side(4)")
    d.cap("ตรวจครบ → กด<b>ส่งผลตรวจ</b> ดูสรุปก่อนส่ง", 0.3)
    d.click(fl.locator("#btnSubmit"), after=1.6)
    d.click(fl.locator(".sx"), after=0.2)
    fl.locator("#rcpt").wait_for(timeout=15000)
    d.wait(1.0)
    d.cap("ได้<b>ใบรับ</b>ทันที — ถ้าไม่มีสัญญาณ ระบบเก็บไว้ในเครื่องแล้วส่งให้เอง", 4)
    s.stop()


def s_dash(b):
    s = Shot(b, "dash", user="sup1")
    pg, d = s.pg, s.d
    pg.goto(B + "/dashboard")
    pg.wait_for_load_state("networkidle")
    d.wait(1.2)
    s.start()
    d.step("2 · หัวหน้างาน: ภาพรวมทั้งโรงงาน")
    d.cap("หัวหน้างานเปิด<b>ภาพรวม</b> — เห็นผลตรวจทุกโรงงานแบบเรียลไทม์", 3)
    d.hl(pg.locator("#ov-today"))
    d.cap("ตัวเลขสำคัญวันนี้: ต้องตรวจ · ตรวจแล้ว · คุณภาพ · ต้องแก้ไข", 4)
    d.hl(None)
    d.click(pg.locator(".kx-it"), after=1.2)
    d.cap("กดตัวเลข → ดูต่อได้ทันที เช่น <b>เวลาตรวจรวม</b> แยกโรงงาน / พื้นที่", 3.6)
    pg.keyboard.press("Escape")
    d.wait(0.8)
    todo = pg.locator("#todo")
    d.box(todo)
    d.wait(0.8)
    d.hl(todo)
    d.cap("<b>ต้องจัดการตอนนี้</b> — ค่า NG เมื่อครู่ขึ้นที่นี่ทันที", 4.2)
    first = pg.locator("#todo .qx-fx, #todo li").first
    if first.count():
        d.hl(first)
        d.cap("ทุกรายการบอกว่าถึงขั้นไหน · ใครรับผิดชอบ · ค้างมานานเท่าไร", 3.6)
    d.hl(None)
    area = pg.locator(".lay-grid, #areas, .card").first
    d.scroll(0)
    d.wait(0.6)
    s.stop()


def _last(sql):
    import sqlite3
    c = sqlite3.connect(os.path.join(VID, "data", "demo.db"))
    return c.execute(sql).fetchone()[0]


def s_alert(b):
    aid = _last("SELECT id FROM cs_alerts WHERE alert_type<>'approval' AND title LIKE 'NG:%' ORDER BY id DESC LIMIT 1")
    s = Shot(b, "alert", user="sup1")
    pg, d = s.pg, s.d
    pg.goto(f"{B}/alerts/{aid}")
    pg.wait_for_load_state("networkidle")
    d.wait(0.8)
    s.start()
    d.step("3 · ค่าผิดปกติ → งานแก้ไข")
    d.cap("ค่า NG สร้าง<b>แจ้งเตือนอัตโนมัติ</b> ส่งถึงหัวหน้างานทันที", 3.2)
    d.hl(pg.locator(".card", has_text="รายละเอียด").first)
    d.cap("เห็นค่าที่วัด เกณฑ์ หมายเหตุของช่าง — กดดูผลตรวจ / กราฟได้", 3.4)
    d.hl(pg.locator("text=ใหม่").first.locator("xpath=ancestor::*[contains(@class,'steps') or contains(@class,'stepper') or self::ol][1]") if False else None)
    d.cap("ติดตามเป็นขั้น: <b>ใหม่ → รับทราบ → กำลังแก้ไข → แก้ไขแล้ว → ปิดงาน</b>", 3.2)
    d.click(pg.locator("button", has_text="รับทราบ").first, nav=True, after=1.4)
    d.cap("หัวหน้ากด<b>รับทราบ</b> — ระบบบันทึกเวลา และผู้รับผิดชอบ", 2.8)
    sel = pg.locator("select").filter(has=pg.locator("option", has_text="ประเสริฐ")).first
    if sel.count():
        d.click(sel, after=0.3)
        sel.select_option(label=[o for o in sel.locator("option").all_inner_texts() if "ประเสริฐ" in o][0])
        d.wait(0.6)
        d.click(pg.locator("button", has_text="มอบหมาย").first, nav=True, after=1.2)
        d.cap("มอบหมายให้ช่างที่รับผิดชอบ — ขึ้นในงานของช่างทันที", 2.6)
    d.click(pg.locator("button", has_text="สร้างงานแก้ไข").first, nav=True, after=1.6)
    d.cap("เปิด<b>งานแก้ไข (CAPA)</b> — กำหนดวันเสร็จ แนบรูปก่อน / หลังแก้ไข ติดตามจนปิดงาน", 4.2)
    d.hl(None)
    s.stop()


def s_trend(b):
    s = Shot(b, "trend", user="sup1")
    pg, d = s.pg, s.d
    pg.goto(f"{B}/trends?form=1")
    pg.wait_for_load_state("networkidle")
    d.wait(1.0)
    s.start()
    d.step("4 · วิเคราะห์แนวโน้ม")
    d.cap("<b>แนวโน้ม · SPC</b> ของทุกหัวข้อ — คำนวณให้อัตโนมัติจากผลตรวจทุกครั้ง", 3.4)
    tbl = pg.locator("table").first
    d.box(tbl)
    d.hl(tbl)
    d.cap("เห็นหัวข้อที่เริ่มหลุดเกณฑ์ และค่า Cpk — แก้ก่อนเครื่องเสีย", 3.6)
    d.hl(None)
    row = pg.locator("table tr", has_text="Discharge Pressure").first
    if row.count():
        d.click(row, after=2.0)
        d.cap("กดหัวข้อ → กราฟย้อนหลังพร้อมเส้นเกณฑ์", 3.4)
    s.stop()


def s_approve(b):
    sid = _last("SELECT id FROM cs_submissions ORDER BY id DESC LIMIT 1")
    s = Shot(b, "approve", user="sup1")
    pg, d = s.pg, s.d

    def to(sel, off=96):
        s.wait_voice()
        pg.evaluate("([s,o]) => { let q = null; try { q = document.querySelector(s); } catch (x) {} const e = q || [...document.querySelectorAll('h2')].find(h => h.textContent.includes(s));"
                    " if (e) window.scrollTo({top: e.getBoundingClientRect().top + scrollY - o, behavior: 'smooth'}); }", [sel, off])
        d.wait(1.1)

    pg.goto(f"{B}/submissions/{sid}")
    pg.wait_for_load_state("networkidle")
    d.wait(0.8)
    s.start()
    d.step("4 · อนุมัติ + รายงานประจำเดือน")
    tr = pg.locator("tr", has_text="Discharge Pressure").first
    if tr.count():
        d.hl(tr)
    d.cap("@r1", 0)
    s.wait_voice(0.2)
    d.hl(None)
    d.click(pg.locator("button", has_text="อนุมัติ").last, nav=True, after=0.8)
    d.cap("@r2", 0)
    s.wait_voice()
    pg.goto(f"{B}/reports")
    pg.wait_for_load_state("networkidle")
    d.wait(0.5)
    tab = pg.locator("button, a", has_text="ประจำเดือน").first
    if tab.count():
        d.click(tab, after=0.6)
    d.cap("@r3", 0)
    s.wait_voice(0.1)
    pg.goto(f"{B}/reports/monthly")
    pg.wait_for_load_state("networkidle")
    w = pg.evaluate("(() => { const r = [...document.querySelectorAll('table,.kpis')].map(e => e.getBoundingClientRect()); return Math.max(...r.map(x => x.right)) - Math.min(...r.map(x => x.left)); })()")
    z = round(min(1.9, 1500 / max(w, 600)), 2)
    pg.evaluate("z => { document.body.style.zoom = z; }", z)
    d.step("")
    pg.evaluate("window.scrollTo(0, 0)")
    d.wait(0.6)
    d.hl(pg.locator(".kpis").first, pad=4)
    d.cap("@r4", 0)
    s.wait_voice()
    d.hl(None)
    to("สรุปรายโรงงาน")
    d.cap("@r5", 0)
    to("รอบตรวจรายวัน")
    d.cap("@r6", 0)
    s.wait_voice(0)
    to("หัวข้อที่พบ NG บ่อยที่สุด", 60)
    to("งานแก้ไข / ป้องกัน (CAPA)", 140)
    d.cap("@r7", 0)
    to("h1", 400)
    pg.evaluate("window.scrollTo({top: 0, behavior: 'smooth'})")
    d.wait(0.9)
    exp = pg.locator("a", has_text="ดาวน์โหลด PDF").first
    d.hl(exp.locator("xpath=..")) if exp.count() else None
    d.cap("@r8", 0)
    if exp.count():
        d.point(exp)
    s.stop()


def s_energy(b):
    s = Shot(b, "energy", user="sup1")
    pg, d = s.pg, s.d
    pg.goto(f"{B}/energy/")
    pg.wait_for_load_state("networkidle")
    d.wait(1.2)
    s.start()
    d.step("6 · Energy · พลังงาน")
    d.cap("<b>Energy</b> — ดึงค่ามิเตอร์ไฟฟ้า / น้ำ จาก SCADA อัตโนมัติทุกวัน", 3.4)
    cards = pg.locator(".cr-kpis").first
    if cards.count():
        d.hl(cards)
        d.cap("เห็นการใช้ไฟ / น้ำ ค่าใช้จ่าย และ CO₂ รายวัน เทียบวันก่อนหน้า", 3.6)
        d.hl(None)
    d.scroll(620)
    d.wait(1.2)
    d.cap("แยกตามโรงงาน / หน่วยงาน — วางแผนประหยัดพลังงานได้จากข้อมูลจริง", 3.4)
    d.scroll(0)
    s.stop()


SCENES = {"title": s_title, "problem": s_problem, "phone": s_phone, "dash": s_dash, "alert": s_alert,
          "trend": s_trend, "approve": s_approve, "energy": s_energy,
          "compare": s_compare, "benefits": s_benefits, "closing": s_closing}

if __name__ == "__main__":
    names = sys.argv[1:] or list(SCENES)
    with sync_playwright() as p:
        b = p.chromium.launch(executable_path=EXE)
        for n in names:
            SCENES[n](b)
        b.close()
