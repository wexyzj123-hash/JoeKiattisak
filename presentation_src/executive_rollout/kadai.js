// E-Checksheet — เด็คนำเสนอคณะกรรมการ (แบบทางการ · เล่าเรื่องแบบแก้ปัญหา: ที่มา → ปัญหา → สาเหตุ → แนวทาง → ผลลัพธ์ → การนำไปใช้)
const path = require("path");
const fs = require("fs");
const pptxgen = require("pptxgenjs");
const React = require("react");
const RDS = require("react-dom/server");
const sharp = require("sharp");
const Lu = require("react-icons/lu");
const SKILL = "/root/.claude/skills/synced/fb7d4019-3565-42d7-8445-535e79840cdb_1a2a7c9a-d690-4540-a1b2-6f9367fcc0ce/pptx";
const { applyTheme } = require(SKILL + "/scripts/apply_theme.js");

const IMG = (f) => path.join(__dirname, "img", f);
const OUT = path.join(__dirname, "E-Checksheet_Kadai_Rollout.pptx");

const THEME = {
  name: "E-Checksheet Formal",
  headFontFace: "Leelawadee UI",
  bodyFontFace: "Leelawadee UI",
  colors: {
    dk1: "0F1B3D", lt1: "FFFFFF", dk2: "142A75", lt2: "EEF2F9",
    accent1: "1D4ED8", accent2: "E07A1F", accent3: "15803D", accent4: "C2410C", accent5: "5B6782", accent6: "0E7490",
    hlink: "1D4ED8", folHlink: "5B6782",
  },
};
const HEX = THEME.colors;

function pick(...names) { for (const n of names) if (Lu[n]) return Lu[n]; throw new Error("no icon: " + names.join("/")); }
async function icon(comp, color, px = 256) {
  const svg = RDS.renderToStaticMarkup(React.createElement(comp, { color: "#" + color, size: px, strokeWidth: 1.8 }));
  const buf = await sharp(Buffer.from(svg)).resize(px, px).png().toBuffer();
  return "image/png;base64," + buf.toString("base64");
}
// ธีมของ Office ใช้ Angsana/Cordia กับอักษรไทย (ชุด cs) → ตั้งเป็นฟอนต์ของเด็ค
async function thaiFonts(file, face) {
  const JSZip = require("jszip");
  const zip = await JSZip.loadAsync(fs.readFileSync(file));
  for (const name of Object.keys(zip.files).filter((n) => /^ppt\/theme\/theme\d+\.xml$/.test(n))) {
    let x = await zip.file(name).async("string");
    const fix = (b) => b.replace(/<a:cs typeface="[^"]*"\/>/, `<a:cs typeface="${face}"/>`).replace(/<a:font script="Thai" typeface="[^"]*"\/>/, `<a:font script="Thai" typeface="${face}"/>`);
    x = x.replace(/<a:majorFont>[\s\S]*?<\/a:majorFont>/, fix).replace(/<a:minorFont>[\s\S]*?<\/a:minorFont>/, fix);
    zip.file(name, x);
  }
  fs.writeFileSync(file, await zip.generateAsync({ type: "nodebuffer", compression: "DEFLATE" }));
}

(async () => {
  const want = {
    pen: ["LuPencilLine", "LuPencil"], clock: ["LuClockAlert", "LuClock"], alert: ["LuTriangleAlert", "LuAlertTriangle"], folder: ["LuFolderSearch", "LuSearch"],
    qr: ["LuQrCode", "LuScanLine"], pulse: ["LuActivity"], chart: ["LuChartLine", "LuLineChart"], wrench: ["LuWrench"], phone: ["LuSmartphone"],
    wifi: ["LuWifiOff"], db: ["LuDatabase"], bell: ["LuBell"], users: ["LuUsers"], shield: ["LuShieldCheck"], zap: ["LuZap"], file: ["LuFileText"],
    target: ["LuTarget"], layers: ["LuLayers"], server: ["LuServer"], monitor: ["LuMonitor"], eye: ["LuEye"], route: ["LuRoute", "LuMap"],
    msg: ["LuMessagesSquare", "LuMessageCircle"], search: ["LuSearch"], fish: ["LuFish"], help: ["LuCircleHelp", "LuHelpCircle"],
    check: ["LuCircleCheck", "LuCheckCircle"], arrow: ["LuArrowRight"], coins: ["LuCoins"], heart: ["LuHeartHandshake", "LuHeart"],
    rocket: ["LuRocket"], book: ["LuBookOpen"], cpu: ["LuCpu"], flask: ["LuFlaskConical", "LuTestTube"], rotate: ["LuRefreshCw"],
    factory: ["LuFactory"], gauge: ["LuGauge"], snow: ["LuSnowflake"], flame: ["LuFlame"], drop: ["LuDroplets", "LuDroplet"], wind: ["LuWind"],
    tool: ["LuHammer"], user: ["LuUserCheck"], crown: ["LuBriefcase"], settings: ["LuSettings"], leaf: ["LuLeaf"], timer: ["LuTimer"],
    clip: ["LuClipboardList", "LuClipboard"], link: ["LuLink2", "LuLink"], cloudoff: ["LuCloudOff"], tv: ["LuTv"],
  };
  const I = {};
  for (const [k, names] of Object.entries(want)) {
    I[k] = await icon(pick(...names), HEX.dk2);
    I[k + "_w"] = await icon(pick(...names), "FFFFFF");
    I[k + "_o"] = await icon(pick(...names), HEX.accent2);
    I[k + "_g"] = await icon(pick(...names), HEX.accent3);
  }

  const pres = new pptxgen();
  pres.layout = "LAYOUT_WIDE";                     // 13.333 × 7.5 นิ้ว
  pres.theme = { headFontFace: THEME.headFontFace, bodyFontFace: THEME.bodyFontFace };
  pres.title = "E-Checksheet — ระบบตรวจเช็คเครื่องจักรแบบดิจิทัล";
  pres.subject = "Kadai และเงื่อนไขการขยายผลสู่ทั้งองค์กร";
  pres.author = "ทีมงาน Utility";
  const C = pres.SchemeColor;
  const MX = 0.6, CW = 13.333 - 2 * MX;

  // ── เลย์เอาต์ ──
  pres.defineSlideMaster({
    title: "Cover", background: { color: C.text2 },
    objects: [
      { placeholder: { options: { name: "title", type: "title", x: MX, y: 2.1, w: 6.6, h: 1.2, fontSize: 54, bold: true, color: C.background1, align: "left", valign: "middle", margin: 0 }, text: "" } },
      { placeholder: { options: { name: "body", type: "body", x: MX, y: 3.4, w: 6.4, h: 1.3, fontSize: 21, color: C.background2, valign: "top", margin: 0, lineSpacingMultiple: 1.2 }, text: "" } },
    ],
  });
  pres.defineSlideMaster({
    title: "Content", background: { color: C.background1 },
    margin: [0.5, 0.6, 0.6, 0.6],
    objects: [
      { placeholder: { options: { name: "kicker", type: "body", x: MX, y: 0.4, w: 9.5, h: 0.38, fontSize: 13, bold: true, color: C.accent1, align: "left", valign: "middle", margin: 0 }, text: "" } },
      { placeholder: { options: { name: "title", type: "title", x: MX, y: 0.85, w: CW, h: 0.95, fontSize: 30, bold: true, color: C.text2, align: "left", valign: "middle", margin: 0 }, text: "" } },
      { text: { text: "E-Checksheet  ·  Digital Machine Inspection System", options: { x: MX, y: 7.02, w: 8, h: 0.3, fontSize: 10, color: C.accent5, margin: 0, valign: "middle" } } },
    ],
    slideNumber: { x: 12.1, y: 7.02, w: 0.63, h: 0.3, fontSize: 10, color: C.accent5, align: "right", margin: 0 },
  });
  pres.defineSlideMaster({
    title: "Dark", background: { color: C.text2 },
    margin: [0.5, 0.6, 0.6, 0.6],
    objects: [
      { placeholder: { options: { name: "kicker", type: "body", x: MX, y: 0.4, w: 9.5, h: 0.38, fontSize: 13, bold: true, color: "93C5FD", align: "left", valign: "middle", margin: 0 }, text: "" } },
      { placeholder: { options: { name: "title", type: "title", x: MX, y: 0.85, w: CW, h: 0.95, fontSize: 30, bold: true, color: C.background1, align: "left", valign: "middle", margin: 0 }, text: "" } },
    ],
    slideNumber: { x: 12.1, y: 7.02, w: 0.63, h: 0.3, fontSize: 10, color: "B8C4E0", align: "right", margin: 0 },
  });

  // ── ตัวช่วย ──
  let oid = 0; const nm = (s) => `${s}-${++oid}`;
  const T = (s, text, o) => s.addText(text, { isTextBox: true, margin: 0, valign: "top", fontSize: 15, color: C.text1, objectName: nm("text"), ...o });
  function head(s, kicker, title) { s.addText(kicker, { placeholder: "kicker" }); s.addText(title, { placeholder: "title" }); }
  const STAGES = ["ที่มา", "ปัญหา", "สาเหตุ", "แนวทางแก้ไข", "ผลลัพธ์", "การนำไปใช้"];
  // ลวดลายประจำเด็ค: แถบลำดับเรื่อง — คณะกรรมการเห็นว่าตอนนี้อยู่ขั้นไหนของเรื่อง
  function track(s, at, dark = false) {
    const w = 1.0, g = 0.07, x0 = 13.333 - MX - (STAGES.length * w + (STAGES.length - 1) * g);
    STAGES.forEach((t, i) => {
      const on = i === at, done = i < at, x = x0 + i * (w + g);
      s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y: 0.42, w, h: 0.32, rectRadius: 0.16,
        fill: { color: on ? (dark ? C.background1 : C.text2) : (dark ? "2A3F8F" : C.background2) }, line: { color: on ? (dark ? C.background1 : C.text2) : (dark ? "2A3F8F" : C.background2), width: 0.75 }, objectName: nm("track") });
      T(s, (done ? "✓ " : "") + t, { x, y: 0.42, w, h: 0.32, fontSize: 10, bold: on, align: "center", valign: "middle",
        color: on ? (dark ? C.text2 : C.background1) : (dark ? "B8C4E0" : C.accent5) });
    });
  }
  function card(s, x, y, w, h, opts = {}) {
    s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y, w, h, rectRadius: 0.1, fill: { color: opts.fill || C.background2 }, line: { color: opts.line || opts.fill || C.background2, width: opts.lw || 0.75 },
      shadow: opts.shadow ? { type: "outer", color: "1E2A4A", opacity: 0.16, blur: 8, offset: 2, angle: 90 } : undefined, objectName: nm("card") });
  }
  function bubble(s, x, y, d, img, fill = C.text2) {
    s.addShape(pres.shapes.OVAL, { x, y, w: d, h: d, fill: { color: fill }, line: { color: fill, width: 0.5 }, objectName: nm("icon-bg") });
    const p = d * 0.52; s.addImage({ data: img, x: x + (d - p) / 2, y: y + (d - p) / 2, w: p, h: p, objectName: nm("icon") });
  }
  function num(s, x, y, d, n, fill = C.text2, color = C.background1, size = 16) {
    s.addShape(pres.shapes.OVAL, { x, y, w: d, h: d, fill: { color: fill }, line: { color: fill, width: 0.5 }, objectName: nm("num") });
    T(s, String(n), { x, y, w: d, h: d, fontSize: size, bold: true, color, align: "center", valign: "middle" });
  }
  function shot(s, file, x, y, w, h, alt) {
    s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x: x - 0.06, y: y - 0.06, w: w + 0.12, h: h + 0.12, rectRadius: 0.08, fill: { color: C.background1 }, line: { color: "D5DCEB", width: 0.75 },
      shadow: { type: "outer", color: "1E2A4A", opacity: 0.22, blur: 10, offset: 3, angle: 90 }, objectName: nm("frame") });
    s.addImage({ path: IMG(file), x, y, w, h, objectName: nm("screenshot"), altText: alt });
  }
  function phone(s, file, x, y, h, alt, ratio) {
    const w = h * ratio;
    s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x: x - 0.08, y: y - 0.08, w: w + 0.16, h: h + 0.16, rectRadius: 0.18, fill: { color: "111827" }, line: { color: "111827", width: 0.5 },
      shadow: { type: "outer", color: "1E2A4A", opacity: 0.3, blur: 12, offset: 3, angle: 90 }, objectName: nm("phone") });
    s.addImage({ path: IMG(file), x, y, w, h, objectName: nm("phone-screen"), altText: alt });
    return w;
  }
  function arrowR(s, x, y, w, color = C.accent5) {
    s.addShape(pres.shapes.LINE, { x, y, w, h: 0, line: { color, width: 2, endArrowType: "triangle" }, objectName: nm("arrow") });
  }
  function arrowD(s, x, y, h, color = C.accent5) {
    s.addShape(pres.shapes.LINE, { x, y, w: 0, h, line: { color, width: 2, endArrowType: "triangle" }, objectName: nm("arrow") });
  }
  // แถบสรุปข้อความหลักของสไลด์ (ตำแหน่งเดียวกันทุกสไลด์)
  function takeaway(s, text, color = C.text2) {
    s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x: MX, y: 6.28, w: CW, h: 0.5, rectRadius: 0.08, fill: { color }, line: { color, width: 0.5 }, objectName: nm("takeaway") });
    T(s, text, { x: MX + 0.3, y: 6.28, w: CW - 0.6, h: 0.5, fontSize: 15, bold: true, color: C.background1, valign: "middle" });
  }

  // ═══════════════ E-Checksheet · Kadai และเงื่อนไขการขยายผลสู่ทั้งองค์กร (ข้อเสนอต่อผู้บริหาร) ═══════════════
  const lvl = (t) => ({ text: t, options: { bold: true, align: "center", color: C.background1, fill: { color: t === "สูง" ? "C2410C" : "D97706" } } });
  const hd = (t) => ({ text: t, options: { bold: true, color: C.background1, fill: { color: C.text2 }, align: "center" } });
  const zebra = (i) => ({ color: i % 2 ? C.background1 : C.background2 });

  // 1 ── ปก
  let s = pres.addSlide({ masterName: "Cover" });
  T(s, "ข้อเสนอต่อผู้บริหาร  ·  Executive Proposal", { x: MX, y: 1.35, w: 6.6, h: 0.4, fontSize: 14, bold: true, color: "93C5FD" });
  s.addText("E-Checksheet", { placeholder: "title" });
  s.addText("จากต้นแบบฝ่าย Utility\nสู่มาตรฐานการตรวจเช็คทั้งองค์กร", { placeholder: "body" });
  T(s, "Kadai (課題)  ·  เงื่อนไขความสำเร็จ  ·  แผนขยายผล  ·  สิ่งที่ขอ", { x: MX, y: 4.95, w: 6.6, h: 0.4, fontSize: 14, color: "B8C4E0" });
  shot(s, "dash.jpg", 7.15, 1.35, 5.55, 3.12, "ภาพรวมการตรวจเช็คทุกโรงงาน");
  shot(s, "report.jpg", 8.35, 3.65, 4.35, 2.45, "รายงานประจำเดือน");
  T(s, "ทีม Utility  ·  E-Checksheet v0.99.59", { x: MX, y: 6.6, w: 6, h: 0.35, fontSize: 12, color: "B8C4E0" });

  // 2 ── วันนี้เรามีอะไรแล้ว (ข้อเท็จจริง)
  s = pres.addSlide({ masterName: "Content" });
  head(s, "จุดเริ่มต้นที่พิสูจน์แล้ว  ·  WHERE WE ARE", "ไม่ใช่แนวคิด — เป็นระบบที่ใช้งานจริงแล้วในหน้างาน");
  [[I.factory_w, "ใช้งานจริงที่ฝ่าย Utility", "ตรวจเครื่องจักรสาธารณูปโภค ทุกกะ ทุกวัน · รองรับหลายโรงงาน / พื้นที่", C.accent1],
   [I.rotate_w, "ปรับปรุงต่อเนื่อง", "ซีรีส์ 0.99 ออกแล้ว 59 รุ่นย่อย ตามเสียงผู้ใช้หน้างาน", C.accent6],
   [I.check_w, "ทดสอบอัตโนมัติ 742 กรณี", "รันทุกครั้งก่อนออกรุ่นใหม่ ลดความเสี่ยงระบบพัง", C.accent3],
   [I.phone_w, "แอปมือถือทำงานออฟไลน์", "แอป Android สแกน QR ด้วยกล้อง · ไม่มีสัญญาณก็ตรวจได้", C.accent2],
   [I.link_w, "เชื่อมระบบเดิมได้แล้ว", "UT-CMMS ล็อกอินเดียว · อ่านค่า SCADA · ส่งออก PDF / Excel", C.text2],
   [I.shield_w, "พร้อมใช้งานระยะยาว", "สำรองข้อมูลอัตโนมัติทุกคืน · HTTPS ภายใน · สิทธิ์ตามบทบาท", C.accent4]].forEach(([ic, h1, d1, col], i) => {
    const c2 = i % 3, r2 = Math.floor(i / 3), w = 3.9, x = MX + c2 * (w + 0.2), y = 2.05 + r2 * 2.05;
    card(s, x, y, w, 1.85, { fill: C.background1, line: "D5DCEB", shadow: true });
    bubble(s, x + 0.25, y + 0.3, 0.75, ic, col);
    T(s, h1, { x: x + 1.2, y: y + 0.22, w: w - 1.35, h: 0.75, fontSize: 16, bold: true, color: C.text2, valign: "middle" });
    T(s, d1, { x: x + 1.2, y: y + 0.98, w: w - 1.35, h: 0.8, fontSize: 13, color: C.accent5 });
  });
  takeaway(s, "เรามีของจริงที่ทำงานได้แล้ว — สิ่งที่เหลือคือการขยายผลอย่างเป็นระบบ", C.accent3);

  // 3 ── วิสัยทัศน์
  s = pres.addSlide({ masterName: "Dark" });
  head(s, "วิสัยทัศน์  ·  THE VISION", "หนึ่งแพลตฟอร์ม · ทุกการตรวจเช็ค · ทุกโรงงาน");
  s.addShape(pres.shapes.OVAL, { x: 5.17, y: 2.55, w: 3.0, h: 3.0, fill: { color: C.accent1 }, line: { color: "93C5FD", width: 2 }, objectName: "แกนกลาง" });
  T(s, "E-Checksheet\nแพลตฟอร์มกลาง", { x: 5.17, y: 3.3, w: 3.0, h: 1.0, fontSize: 19, bold: true, color: C.background1, align: "center", valign: "middle" });
  T(s, "ทีมเราเป็นเจ้าภาพ", { x: 5.17, y: 4.25, w: 3.0, h: 0.4, fontSize: 12.5, color: "DBEAFE", align: "center" });
  const spokes = [
    ["Utility", "เครื่องจักรสาธารณูปโภค", true, 1.0, 2.05], ["ซ่อมบำรุง", "PM · ตรวจเครื่องจักรผลิต", false, 9.35, 2.05],
    ["ความปลอดภัย", "Safety patrol · อุปกรณ์ดับเพลิง", false, 1.0, 3.6], ["คุณภาพ / 5ส", "ตรวจประจำวัน · Audit พื้นที่", false, 9.35, 3.6],
    ["อาคาร / ส่วนกลาง", "ห้องไฟฟ้า · ลิฟต์ · ระบบน้ำ", false, 1.0, 5.15], ["ผู้บริหาร", "ภาพรวมทุกหน่วยงานในหน้าเดียว", false, 9.35, 5.15]];
  spokes.forEach(([h1, d1, live, x, y]) => {
    s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y, w: 3.0, h: 1.15, rectRadius: 0.1, fill: { color: live ? "15803D" : "1E3A8A" }, line: { color: live ? "4ADE80" : "3B5BB5", width: 1 }, objectName: nm("spoke") });
    T(s, h1, { x: x + 0.2, y: y + 0.1, w: 2.6, h: 0.42, fontSize: 16, bold: true, color: C.background1 });
    T(s, d1, { x: x + 0.2, y: y + 0.52, w: 2.6, h: 0.5, fontSize: 12, color: "DBEAFE" });
    T(s, live ? "ใช้งานจริงแล้ว" : "พร้อมขยาย", { x: x + 1.65, y: y + 0.1, w: 1.2, h: 0.32, fontSize: 10, bold: true, color: live ? "BBF7D0" : "93C5FD", align: "right" });
    const left = x < 5;
    s.addShape(pres.shapes.LINE, { x: left ? x + 3.0 : 8.1, y: y + 0.57, w: left ? 5.2 - (x + 3.0) : x - 8.1, h: 0, line: { color: "3B5BB5", width: 1.25, dashType: "dash" }, objectName: nm("link") });
  });
  T(s, "ตัวอย่างหน่วยงาน — งานใดที่ \"เดินไปดู · จด · ตัดสิน OK/NG · ติดตามแก้\" ใช้ระบบเดียวกันได้ทันที", { x: MX, y: 6.5, w: CW, h: 0.4, fontSize: 13, color: "B8C4E0", align: "center" });

  // 4 ── ทำไมนำไปใช้ที่อื่นได้ทันที
  s = pres.addSlide({ masterName: "Content" });
  head(s, "ทำไมขยายผลได้เร็ว  ·  BUILT TO SCALE", "หน่วยงานใหม่ \"ตั้งค่า\" ไม่ต้อง \"เขียนโปรแกรมใหม่\"");
  [[I.clip_w, "สร้างแบบฟอร์มเอง", "ลากวางหัวข้อ · วางจาก Excel · แม่แบบพร้อมใช้ · ขอแก้ไขผ่านระบบ"],
   [I.timer_w, "รอบตรวจทุกความถี่", "ทุกกะ / วัน / สัปดาห์ / เดือน · ติดตามตรวจตรงเวลา / ขาดตรวจ"],
   [I.qr_w, "QR ต่อเครื่อง / จุดตรวจ", "พิมพ์ป้ายจากระบบ · นำเข้ารายการเครื่องด้วย CSV"],
   [I.bell_w, "แจ้งเตือนเป็นลำดับขั้น", "NG → หัวหน้า → ส่งต่อขั้นถัดไป · มอบหมาย · CAPA"],
   [I.file_w, "อนุมัติ + รายงาน", "ลงนามอิเล็กทรอนิกส์ · รายงานวัน / สัปดาห์ / เดือน · PDF / Excel"],
   [I.users_w, "สิทธิ์ตามบทบาท / หลายโรงงาน", "ผู้ดูแล · หัวหน้า · ช่าง · ผู้ดู · แยกโรงงานและพื้นที่"]].forEach(([ic, h1, d1], i) => {
    const c2 = i % 3, r2 = Math.floor(i / 3), w = 3.9, x = MX + c2 * (w + 0.2), y = 2.05 + r2 * 2.05;
    card(s, x, y, w, 1.85, { fill: C.background1, line: "D5DCEB", shadow: true });
    bubble(s, x + 0.25, y + 0.3, 0.75, ic, C.accent1);
    T(s, h1, { x: x + 1.2, y: y + 0.22, w: w - 1.35, h: 0.75, fontSize: 16, bold: true, color: C.text2, valign: "middle" });
    T(s, d1, { x: x + 1.2, y: y + 0.98, w: w - 1.35, h: 0.8, fontSize: 13, color: C.accent5 });
  });
  takeaway(s, "ทุกฟังก์ชันออกแบบให้ \"ตั้งค่าใหม่\" ได้ — ใช้กับการตรวจเช็คแบบใดก็ได้ในองค์กร");

  // 5 ── Kadai
  s = pres.addSlide({ masterName: "Content" });
  head(s, "Kadai (課題) ของระบบ  ·  HONEST CHALLENGES", "สิ่งที่ต้องแก้ก่อน หากหน่วยงานอื่นจะนำไปใช้");
  const kd = [
    ["1", "ฐานข้อมูลแบบไฟล์เดียว (SQLite) บนเครื่องเดียว", "ผู้ใช้หลายหน่วยงานพร้อมกัน · เครื่องเสียเครื่องเดียวกระทบทุกคน", "สูง"],
    ["2", "พึ่งพาผู้พัฒนาหลักคนเดียว", "ขยายแล้วดูแลและพัฒนาต่อไม่ทัน", "สูง"],
    ["3", "ผู้ใช้ยังผูกกับกระดาษ / ความเคยชินเดิม", "ใช้ไม่ครบ ข้อมูลไม่สมบูรณ์ ระบบไม่เกิดคุณค่า", "สูง"],
    ["4", "ยังไม่มีค่าก่อนเริ่ม (Baseline) สำหรับวัดผล", "พิสูจน์คุณค่าเป็นตัวเลขต่อผู้บริหารไม่ได้", "สูง"],
    ["5", "ตั้งค่าข้อมูลหลักใช้แรงช่วงเริ่ม", "เครื่องจักร · แบบฟอร์ม · รอบตรวจ · ป้าย QR ของหน่วยงานใหม่", "กลาง"],
    ["6", "สัญญาณ Wi-Fi และอุปกรณ์หน้างาน", "บางจุดตรวจไม่มีสัญญาณ / ไม่มีอุปกรณ์ส่วนกลาง", "กลาง"],
    ["7", "การอนุมัติด้านความปลอดภัยจาก IT", "ใบรับรอง HTTPS ภายใน · บัญชีผู้ใช้ · นโยบายเครื่องแม่ข่าย", "กลาง"],
    ["8", "ระบบที่ต้องเชื่อมต่างกันในแต่ละหน่วยงาน", "SCADA / ฐานข้อมูลเดิมของแต่ละพื้นที่", "กลาง"]];
  const krows = [[hd("#"), hd("Kadai"), hd("ผลกระทบเมื่อขยายผล"), hd("ระดับ")]];
  kd.forEach(([n, k, e, l], i) => krows.push([{ text: n, options: { bold: true, align: "center", color: C.text2, fill: zebra(i) } },
    { text: k, options: { bold: true, color: C.text2, fill: zebra(i) } }, { text: e, options: { color: C.text1, fill: zebra(i) } }, lvl(l)]));
  s.addTable(krows, { x: MX, y: 1.95, w: CW, colW: [0.55, 4.6, 5.88, 1.1], rowH: 0.47, fontSize: 12.5, valign: "middle", margin: [0, 0.12, 0, 0.12],
    border: { type: "solid", pt: 0.75, color: "D5DCEB" }, objectName: "ตาราง Kadai" });
  takeaway(s, "เราเห็นปัญหาเองก่อน — และทุกข้อมีแผนแก้ที่ชัดเจน (หน้าถัดไป)", C.accent2);

  // 6 ── Kadai → มาตรการ
  s = pres.addSlide({ masterName: "Content" });
  head(s, "แผนแก้ Kadai  ·  COUNTERMEASURES", "ทุกข้อมีมาตรการ ผู้รับผิดชอบ และช่วงเวลา");
  const cm = [
    ["1", "ย้ายขึ้นเครื่องแม่ข่าย (VM) ของ IT · สำรองข้อมูลไปไดรฟ์แยก · ย้ายฐานข้อมูลไป SQL Server ก่อนขยายทั้งโรงงาน", "IT + ทีมเรา", "ก่อนเฟส 2"],
    ["2", "ตั้งทีมกลาง (CoE) · คู่มือ · ทดสอบอัตโนมัติทุกรุ่น (มีแล้ว) · เก็บโค้ดในระบบกลาง", "ทีมเรา", "เฟส 1"],
    ["3", "Key user ทุกหน่วยงาน · ใช้คู่ขนานช่วงสั้น แล้วกำหนดวันเลิกกระดาษ", "หัวหน้าหน่วยงาน", "เฟส 1"],
    ["4", "เก็บค่าก่อนเริ่ม 1 เดือน ก่อนเปิดใช้ทุกหน่วยงาน", "หน่วยงาน + ทีมเรา", "ก่อนเริ่ม"],
    ["5", "คลังแม่แบบฟอร์ม · นำเข้า CSV / Excel · ชุดเริ่มต้นสำหรับหน่วยงานใหม่", "ทีมเรา", "เฟส 1"],
    ["6", "แอปออฟไลน์ (มีแล้ว) · แท็บเล็ตส่วนกลางประจำจุดตรวจ", "หน่วยงาน + IT", "เฟส 1"],
    ["7", "ส่งตรวจความปลอดภัยกับ IT · HTTPS ภายใน (มีแล้ว) · ล็อกอินบัญชีองค์กร", "IT + ทีมเรา", "เฟส 1–2"],
    ["8", "ตัวเชื่อมมาตรฐาน + หน้าวินิจฉัยแหล่งข้อมูล (มีแล้ว) ใช้ซ้ำทุกหน่วยงาน", "ทีมเรา", "ตามความต้องการ"]];
  const crows = [[hd("#"), hd("มาตรการ"), hd("ผู้รับผิดชอบ"), hd("ช่วงเวลา")]];
  cm.forEach(([n, m, o, t], i) => crows.push([{ text: n, options: { bold: true, align: "center", color: C.text2, fill: zebra(i) } },
    { text: m, options: { color: C.text1, fill: zebra(i) } }, { text: o, options: { bold: true, color: C.text2, fill: zebra(i), align: "center" } },
    { text: t, options: { color: C.accent1, bold: true, fill: zebra(i), align: "center" } }]));
  s.addTable(crows, { x: MX, y: 1.95, w: CW, colW: [0.55, 7.98, 2.0, 1.6], rowH: 0.47, fontSize: 12.5, valign: "middle", margin: [0, 0.12, 0, 0.12],
    border: { type: "solid", pt: 0.75, color: "D5DCEB" }, objectName: "ตารางมาตรการ" });
  takeaway(s, "ครึ่งหนึ่งของมาตรการมีอยู่ในระบบแล้ว — ที่เหลือคือการตัดสินใจและทรัพยากร", C.accent3);

  // 7 ── เงื่อนไขที่ทำให้เกิดขึ้นได้จริง
  s = pres.addSlide({ masterName: "Content" });
  head(s, "เงื่อนไขความสำเร็จ  ·  CONDITIONS FOR SUCCESS", "8 เงื่อนไข ที่ทำให้การขยายผลเกิดขึ้นได้จริง");
  [[I.crown_w, "ผู้บริหารเป็นเจ้าภาพ", "ประกาศเป็นโครงการ DX ขององค์กร"],
   [I.users_w, "ทีมกลางดูแลแพลตฟอร์มเดียว", "ทีมเราเป็น CoE ไม่แยกพัฒนาหลายระบบ"],
   [I.server_w, "โครงสร้างพื้นฐานจาก IT", "VM · สำรองข้อมูล · Wi-Fi / อุปกรณ์"],
   [I.layers_w, "มาตรฐานข้อมูลและแม่แบบ", "ชื่อเครื่อง · พื้นที่ · แบบฟอร์มกลาง"],
   [I.user_w, "Key user ทุกหน่วยงาน", "มีเวลาตั้งค่า อบรม และช่วยเพื่อนร่วมงาน"],
   [I.leaf_w, "นโยบายเลิกกระดาษ", "กำหนดวันตัดเมื่อผ่านเกณฑ์นำร่อง"],
   [I.chart_w, "ตัวชี้วัดร่วม + รีวิวรายเดือน", "วัดเทียบ Baseline ทุกหน่วยงาน"],
   [I.settings_w, "กติกาการเปลี่ยนแปลง", "ขอแก้ผ่านระบบ · ทดสอบก่อนออกรุ่น"]].forEach(([ic, h1, d1], i) => {
    const c2 = i % 4, r2 = Math.floor(i / 4), w = 2.9, x = MX + c2 * (w + 0.177), y = 2.0 + r2 * 2.1;
    card(s, x, y, w, 1.92, { fill: C.background1, line: "D5DCEB", shadow: true });
    num(s, x + w - 0.55, y + 0.18, 0.38, i + 1, C.background2, C.text2, 11);
    bubble(s, x + 0.22, y + 0.22, 0.66, ic, i < 2 ? C.accent2 : C.accent1);
    T(s, h1, { x: x + 0.22, y: y + 0.95, w: w - 0.4, h: 0.45, fontSize: 15, bold: true, color: C.text2 });
    T(s, d1, { x: x + 0.22, y: y + 1.38, w: w - 0.4, h: 0.45, fontSize: 12, color: C.accent5 });
  });
  takeaway(s, "เงื่อนไข 1–2 สำคัญที่สุด: มีเจ้าภาพ และมีทีมกลางที่ดูแลแพลตฟอร์มเดียว", C.accent2);

  // 8 ── แผนขยายผล
  s = pres.addSlide({ masterName: "Content" });
  head(s, "แผนขยายผล  ·  ROLLOUT ROADMAP", "4 ขั้น — ขยายเมื่อผ่านเกณฑ์ ไม่ใช่ขยายตามปฏิทิน");
  const ph = [
    ["0", "ปัจจุบัน", "Utility", ["ใช้งานจริง", "ปรับตามหน้างานต่อเนื่อง", "เก็บบทเรียนเป็นคู่มือ"], "15803D", "ผ่านแล้ว"],
    ["1", "นำร่อง", "1–2 หน่วยงาน · ประมาณ 3 เดือน", ["เก็บ Baseline ก่อนเริ่ม", "Key user + ใช้คู่ขนาน", "ขึ้น VM ของ IT"], C.accent1, "ตรวจตรงเวลาตามเป้า · เลิกกระดาษได้จริง"],
    ["2", "ขยายทั้งโรงงาน", "ทุกหน่วยงานที่มีงานตรวจ", ["ย้ายฐานข้อมูลไป SQL Server", "คลังแม่แบบกลาง", "ซัพพอร์ต 2 ระดับ"], C.accent6, "ผลวัดดีขึ้นเทียบ Baseline"],
    ["3", "มาตรฐานองค์กร", "ต่อยอด", ["ภาพรวมผู้บริหารทุกหน่วยงาน", "ซ่อมก่อนเสียจากแนวโน้ม", "ขยายสู่โรงงานอื่นในกลุ่ม"], C.text2, "ผู้บริหารใช้ข้อมูล ตัดสินใจเป็นประจำ"]];
  ph.forEach(([n, h1, sub, pts, col, gate], i) => {
    const w = 2.95, g = 0.123, x = MX + i * (w + g), y = 2.0;
    s.addShape(pres.shapes.CHEVRON, { x, y, w, h: 0.75, fill: { color: col }, line: { color: col, width: 0.5 }, objectName: nm("phase") });
    T(s, `เฟส ${n} · ${h1}`, { x: x + 0.5, y, w: w - 0.6, h: 0.75, fontSize: 15, bold: true, color: C.background1, valign: "middle" });
    card(s, x, y + 0.95, w - 0.1, 2.35, { fill: C.background2 });
    T(s, sub, { x: x + 0.18, y: y + 1.05, w: w - 0.4, h: 0.45, fontSize: 12.5, bold: true, color: col === C.text2 ? C.text2 : col });
    T(s, pts.map((p) => ({ text: p, options: { bullet: { indent: 14 }, breakLine: true } })), { x: x + 0.15, y: y + 1.5, w: w - 0.4, h: 1.7, fontSize: 12.5, color: C.text1, paraSpaceAfter: 4 });
    T(s, "เกณฑ์ผ่าน: " + gate, { x, y: y + 3.42, w: w - 0.1, h: 0.62, fontSize: 11.5, bold: true, color: C.accent5, valign: "top" });
  });
  takeaway(s, "เริ่มเล็ก พิสูจน์ด้วยตัวเลข แล้วค่อยขยาย — ความเสี่ยงต่ำ ผลลัพธ์ชัด");

  // 9 ── รูปแบบการดำเนินงาน
  s = pres.addSlide({ masterName: "Content" });
  head(s, "รูปแบบการดำเนินงาน  ·  OPERATING MODEL", "ทุกฝ่ายรู้บทบาทของตัวเอง");
  s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x: 4.67, y: 3.3, w: 4.0, h: 1.75, rectRadius: 0.12, fill: { color: C.text2 }, line: { color: C.text2 }, objectName: "CoE" });
  T(s, "ทีมกลาง (CoE) — ทีมเรา", { x: 4.8, y: 3.42, w: 3.75, h: 0.45, fontSize: 17, bold: true, color: C.background1, align: "center" });
  T(s, "ดูแลแพลตฟอร์มและรุ่น · คลังแม่แบบ\nอบรม Key user · ซัพพอร์ตระดับ 2\nทดสอบอัตโนมัติก่อนออกรุ่น", { x: 4.8, y: 3.88, w: 3.75, h: 1.1, fontSize: 12.5, color: "DBEAFE", align: "center" });
  [["ผู้บริหาร", "เจ้าภาพ · อนุมัติทรัพยากร · รีวิว KPI รายเดือน", 4.67, 2.2, C.accent2],
   ["หน่วยงานผู้ใช้", "Key user · ตั้งค่าข้อมูลหลัก · ซัพพอร์ตระดับ 1", 0.6, 3.75, C.accent1],
   ["IT", "เครื่องแม่ข่าย · เครือข่าย · ความปลอดภัย · สำรองข้อมูล", 8.73, 3.75, C.accent6],
   ["ผู้ใช้หน้างาน", "ตรวจ · บันทึก · แจ้งปัญหาและข้อเสนอแนะผ่านระบบ", 4.67, 5.3, C.accent3]].forEach(([h1, d1, x, y, col]) => {
    const w = 4.0, h = 0.95;
    s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y: y - 0.1, w, h, rectRadius: 0.1, fill: { color: C.background1 }, line: { color: col, width: 1.5 }, objectName: nm("role") });
    T(s, h1, { x: x + 0.2, y: y - 0.04, w: w - 0.4, h: 0.38, fontSize: 15, bold: true, color: col });
    T(s, d1, { x: x + 0.2, y: y + 0.33, w: w - 0.4, h: 0.45, fontSize: 12, color: C.text1 });
  });
  takeaway(s, "แพลตฟอร์มเดียว ทีมกลางเดียว — ไม่เกิดระบบซ้ำซ้อนในแต่ละหน่วยงาน");

  // 10 ── ตัวชี้วัด
  s = pres.addSlide({ masterName: "Content" });
  head(s, "ตัวชี้วัดความสำเร็จ  ·  SCORECARD", "วัดทุกหน่วยงานด้วยชุดเดียวกัน — ตัวเลขทั้งหมดดึงจากระบบได้โดยตรง");
  const kpi = [
    ["% ตรวจตรงเวลา", "รอบตรวจที่ทำตรงเวลา ÷ รอบตรวจทั้งหมด", "หน้าติดตามรอบตรวจ / รายงานเดือน"],
    ["เวลาจาก NG ถึงรับทราบ", "นาทีที่หัวหน้ารับทราบหลังพบค่าผิดปกติ", "ประวัติแจ้งเตือน"],
    ["% CAPA ปิดตรงกำหนด", "งานแก้ไขที่ปิดภายในวันกำหนด", "หน้างานแก้ไข (CAPA)"],
    ["ชั่วโมงทำรายงาน / เดือน", "เวลาที่ใช้รวบรวมเอกสารและรายงาน", "สำรวจก่อน-หลัง"],
    ["ใบตรวจกระดาษที่เลิกใช้", "จำนวนแบบฟอร์มกระดาษที่ยกเลิก", "ทะเบียนเอกสารหน่วยงาน"],
    ["หน่วยงานที่ใช้งานจริง", "จำนวนหน่วยงาน / พื้นที่ที่ตรวจผ่านระบบ", "ข้อมูลผู้ใช้ในระบบ"]];
  const krw = [[hd("ตัวชี้วัด"), hd("นิยาม"), hd("แหล่งข้อมูล"), hd("Baseline"), hd("เป้าหมาย")]];
  kpi.forEach(([k, d1, src], i) => krw.push([{ text: k, options: { bold: true, color: C.text2, fill: zebra(i) } }, { text: d1, options: { color: C.text1, fill: zebra(i) } },
    { text: src, options: { color: C.accent5, fill: zebra(i) } }, { text: "—", options: { align: "center", color: C.accent5, fill: zebra(i) } }, { text: "—", options: { align: "center", color: C.accent5, fill: zebra(i) } }]));
  s.addTable(krw, { x: MX, y: 1.95, w: CW, colW: [2.9, 4.0, 3.03, 1.1, 1.1], rowH: 0.56, fontSize: 12.5, valign: "middle", margin: [0, 0.12, 0, 0.12],
    border: { type: "solid", pt: 0.75, color: "D5DCEB" }, objectName: "ตาราง KPI" });
  takeaway(s, "ช่อง Baseline / เป้าหมาย เติมหลังเก็บค่าจริงช่วงนำร่อง — ไม่ใช้ตัวเลขประมาณการ", C.accent5);

  // 11 ── ทำไมทีมเราจะเป็นฝ่ายชนะ
  s = pres.addSlide({ masterName: "Content" });
  head(s, "ทำไมทีมเราคือคำตอบ  ·  WHY OUR TEAM WINS", "เทียบทางเลือกสำหรับงานตรวจเช็คทั้งองค์กร");
  const Y = (t) => ({ text: "✓ " + t, options: { color: C.accent3, bold: true } });
  const N = (t) => ({ text: "△ " + t, options: { color: "B45309" } });
  const X = (t) => ({ text: "✗ " + t, options: { color: "B91C1C" } });
  const opts = [
    ["พิสูจน์แล้วในหน้างานของเรา", Y("ใช้จริงที่ Utility"), N("ต้องทดลองใหม่"), N("ต้องสร้างใหม่"), X("ไม่มีมาตรฐาน")],
    ["ปรับตามหน้างานได้เร็ว", Y("ทีมในองค์กร ปรับเป็นรุ่น"), X("รอผู้ขาย / มีค่าใช้จ่าย"), N("จำกัดตามเครื่องมือ"), Y("แต่ละคนแก้เอง")],
    ["ใช้ได้แม้ไม่มีอินเทอร์เน็ต", Y("เครือข่ายโรงงาน + แอปออฟไลน์"), N("ขึ้นกับผลิตภัณฑ์"), X("ต้องต่ออินเทอร์เน็ต"), N("กระดาษ / ไฟล์")],
    ["ค่าไลเซนส์รายผู้ใช้", Y("ไม่มี"), X("มีทุกปี"), N("Premium บางส่วน"), Y("ไม่มี")],
    ["ข้อมูลอยู่ในบริษัท · เชื่อม SCADA / CMMS", Y("ทำได้แล้ว"), N("ต้องจ้างเชื่อม"), N("ต้องมี Gateway"), X("ไม่ได้")],
    ["เห็นภาพรวมทุกหน่วยงานแบบเรียลไทม์", Y("ภาพรวม + รายงานเดือน"), Y("มี"), N("ต้องทำ Power BI"), X("ไม่ได้")]];
  const orow = [[hd("เกณฑ์"), hd("ขยาย E-Checksheet (ทีมเรา)"), hd("ซื้อซอฟต์แวร์สำเร็จรูป"), hd("Power Apps / M365"), hd("ต่างคนต่างทำ Excel")]];
  opts.forEach((r, i) => orow.push(r.map((c, j) => j === 0 ? { text: c, options: { bold: true, color: C.text2, fill: zebra(i) } }
    : { ...c, options: { ...c.options, fill: j === 1 ? { color: "E8F5EC" } : zebra(i) } })));
  s.addTable(orow, { x: MX, y: 1.95, w: CW, colW: [3.13, 2.75, 2.1, 2.1, 2.05], rowH: 0.6, fontSize: 12, valign: "middle", margin: [0, 0.1, 0, 0.1],
    border: { type: "solid", pt: 0.75, color: "D5DCEB" }, objectName: "ตารางเทียบทางเลือก" });
  takeaway(s, "ทีมเราได้เปรียบเรื่องเวลา ต้นทุน และความเข้าใจหน้างาน — เพราะเราสร้างและใช้มันเองแล้ว", C.accent3);

  // 12 ── ความเสี่ยงของการขยายผล
  s = pres.addSlide({ masterName: "Content" });
  head(s, "ถ้าไม่ทำตอนนี้  ·  COST OF WAITING", "ไม่เริ่มวันนี้ = หลายระบบที่ไม่คุยกันในวันหน้า");
  [[I.layers_o, "ระบบซ้ำซ้อน", "แต่ละหน่วยงานซื้อหรือสร้างเครื่องมือเอง ค่าใช้จ่ายรวมสูงขึ้น และดูแลยาก", "FDEBD8"],
   [I.eye_o, "มองไม่เห็นภาพรวม", "ผู้บริหารยังต้องรอรวบรวมรายงานจากหลายแหล่ง ตัดสินใจช้า", "FDEBD8"],
   [I.alert_o, "ปัญหาเดิมยังอยู่", "กระดาษ คีย์ซ้ำ ขาดตรวจ ค่าผิดปกติรู้ช้า ในทุกหน่วยงานที่ยังไม่เปลี่ยน", "FDEBD8"]].forEach(([ic, h1, d1, bg], i) => {
    const w = 3.9, x = MX + i * (w + 0.2), y = 2.1;
    card(s, x, y, w, 3.3, { fill: C.background1, line: "D5DCEB", shadow: true });
    bubble(s, x + 0.3, y + 0.35, 0.95, ic, bg);
    T(s, h1, { x: x + 0.3, y: y + 1.5, w: w - 0.6, h: 0.5, fontSize: 19, bold: true, color: C.text2 });
    T(s, d1, { x: x + 0.3, y: y + 2.05, w: w - 0.6, h: 1.3, fontSize: 14, color: C.accent5 });
  });
  takeaway(s, "เริ่มนำร่องตอนนี้ = ได้มาตรฐานเดียวก่อนที่ระบบจะแตกเป็นหลายชุด", C.accent2);

  // 13 ── สิ่งที่ขอ
  s = pres.addSlide({ masterName: "Content" });
  head(s, "สิ่งที่ขอจากผู้บริหาร  ·  THE ASK", "5 การตัดสินใจ เพื่อเริ่มเฟสนำร่อง");
  [["แต่งตั้งเจ้าภาพ (Sponsor)", "ประกาศให้ E-Checksheet เป็นโครงการ DX ด้านการตรวจเช็คขององค์กร"],
   ["เครื่องแม่ข่ายจาก IT", "VM สำหรับระบบ + พื้นที่สำรองข้อมูลแยกเครื่อง"],
   ["หน่วยงานนำร่อง 1–2 แห่ง", "พร้อม Key user ที่มีเวลาตั้งค่าและอบรม"],
   ["เวลาของทีมกลาง (CoE)", "ให้ทีมเราดูแลแพลตฟอร์ม ซัพพอร์ต และพัฒนาต่อ"],
   ["นโยบายเลิกกระดาษ", "เมื่อหน่วยงานนำร่องผ่านเกณฑ์ ให้ใช้ระบบแทนกระดาษ"]].forEach(([h1, d1], i) => {
    const y = 2.0 + i * 0.83;
    s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x: MX, y, w: CW, h: 0.7, rectRadius: 0.08, fill: { color: i % 2 ? C.background1 : C.background2 }, line: { color: "D5DCEB", width: 0.75 }, objectName: nm("ask") });
    num(s, MX + 0.18, y + 0.13, 0.44, i + 1, C.accent1, C.background1, 14);
    T(s, h1, { x: MX + 0.85, y, w: 4.2, h: 0.7, fontSize: 16, bold: true, color: C.text2, valign: "middle" });
    T(s, d1, { x: MX + 5.1, y, w: CW - 5.3, h: 0.7, fontSize: 14, color: C.text1, valign: "middle" });
  });
  takeaway(s, "ไม่ต้องลงทุนซื้อระบบใหม่ — สิ่งที่ต้องการคือการตัดสินใจ และทรัพยากรคนกับเครื่อง", C.accent3);

  // 13b ── คำถามที่ผู้บริหารน่าจะถาม
  s = pres.addSlide({ masterName: "Content" });
  head(s, "เตรียมตอบคำถาม  ·  EXPECTED Q&A", "คำถามที่ผู้บริหารน่าจะถาม และแนวทางตอบ");
  [["ถ้าผู้พัฒนาหลักไม่อยู่ ระบบจะเป็นอย่างไร?", "ตั้งทีมกลาง 2–3 คน · คู่มือ · ทดสอบอัตโนมัติ 742 กรณีช่วยให้คนใหม่แก้ไขได้อย่างปลอดภัย"],
   ["รองรับผู้ใช้ทั้งโรงงานได้ไหม?", "นำร่องบนฐานข้อมูลเดิมได้ · ก่อนขยายทั้งโรงงานย้ายไป SQL Server บน VM ของ IT"],
   ["ข้อมูลปลอดภัยแค่ไหน?", "อยู่ในเครือข่ายโรงงาน · HTTPS ภายใน · สิทธิ์ตามบทบาท · สำรองทุกคืน · ส่งตรวจกับ IT ก่อนขยาย"],
   ["ใช้เงินเท่าไร?", "ไม่มีค่าไลเซนส์ · ต้นทุนหลักคือเครื่องแม่ข่าย อุปกรณ์หน้างาน และเวลาคน (สรุปตัวเลขกับ IT ก่อนเสนอ)"],
   ["วัดผลสำเร็จอย่างไร?", "เก็บ Baseline 1 เดือน แล้วเทียบ 6 ตัวชี้วัดในหน้า Scorecard ทุกเดือน"],
   ["ทำไมไม่ซื้อระบบสำเร็จรูป?", "ของเราใช้จริงแล้ว ปรับได้เร็ว ไม่มีค่าไลเซนส์ ใช้ได้แม้ไม่มีอินเทอร์เน็ต และเชื่อมระบบเดิมแล้ว"]].forEach(([q, a], i) => {
    const c2 = i % 2, r2 = Math.floor(i / 2), w = 5.98, x = MX + c2 * (w + 0.17), y = 1.98 + r2 * 1.4;
    card(s, x, y, w, 1.25, { fill: C.background1, line: "D5DCEB", shadow: true });
    T(s, "Q  " + q, { x: x + 0.22, y: y + 0.1, w: w - 0.4, h: 0.42, fontSize: 14.5, bold: true, color: C.text2 });
    T(s, a, { x: x + 0.22, y: y + 0.52, w: w - 0.4, h: 0.68, fontSize: 12.5, color: C.text1 });
  });
  takeaway(s, "ตอบด้วยข้อเท็จจริงจากระบบ — ตัวเลขที่ยังไม่มี ให้ตอบว่าจะวัดอย่างไร ไม่ประมาณเอง", C.accent5);

  // 14 ── ปิด
  s = pres.addSlide({ masterName: "Dark" });
  head(s, "สรุป  ·  SUMMARY", "หนึ่งแพลตฟอร์ม · ทุกการตรวจเช็ค · ทุกโรงงาน");
  [["เรามีแล้ว", "ระบบใช้งานจริง ทดสอบอัตโนมัติ 742 กรณี แอปออฟไลน์ เชื่อมระบบเดิมได้"],
   ["เรารู้ Kadai", "8 ข้อ พร้อมมาตรการ ผู้รับผิดชอบ และช่วงเวลา"],
   ["เงื่อนไขชัดเจน", "เจ้าภาพ · ทีมกลาง · โครงสร้างพื้นฐาน · Key user · นโยบายเลิกกระดาษ"],
   ["ขั้นต่อไป", "อนุมัติเฟสนำร่อง 1–2 หน่วยงาน แล้ววัดผลเทียบ Baseline"]].forEach(([k, t], i) => {
    const y = 2.1 + i * 0.98;
    s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x: MX, y, w: CW, h: 0.82, rectRadius: 0.08, fill: { color: "1E3A8A" }, line: { color: "2E4FA8", width: 0.75 }, objectName: nm("sum") });
    T(s, k, { x: MX + 0.3, y, w: 2.4, h: 0.82, fontSize: 18, bold: true, color: "93C5FD", valign: "middle" });
    T(s, t, { x: MX + 2.75, y, w: CW - 3.05, h: 0.82, fontSize: 15.5, color: C.background1, valign: "middle" });
  });
  T(s, "ทีมเราพร้อมเป็นเจ้าภาพ DX ด้านการตรวจเช็คขององค์กร  ·  ขอบคุณครับ", { x: MX, y: 6.2, w: CW, h: 0.6, fontSize: 19, bold: true, color: C.background1, align: "center", valign: "middle" });

  await pres.writeFile({ fileName: OUT });
  await applyTheme(OUT, THEME);
  await thaiFonts(OUT, THEME.headFontFace);
  console.log("wrote", OUT);
})().catch((e) => { console.error(e); process.exit(1); });
