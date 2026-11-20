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
const OUT = path.join(__dirname, "video_slides.pptx");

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
  pres.subject = "นำเสนอผลงานปรับปรุงต่อคณะกรรมการ";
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

  // ════════ V0 ปก (วิดีโอแข่งขัน) ════════
  let s = pres.addSlide({ masterName: "Cover" });
  T(s, "ผลงานประกวดภายในองค์กร  ·  Internal Improvement Award", { x: MX, y: 1.5, w: 6.6, h: 0.4, fontSize: 14, bold: true, color: "93C5FD" });
  s.addText("E-Checksheet", { placeholder: "title" });
  s.addText("ระบบตรวจเช็คเครื่องจักรแบบดิจิทัล\nDigital Machine Inspection System", { placeholder: "body" });
  s.addImage({ path: IMG("dash.jpg"), x: 7.05, y: 1.45, w: 5.7, h: 3.5625, objectName: "ภาพหน้าจอ: ภาพรวม", altText: "ภาพหน้าจอระบบ" });
  phone(s, "phone_fill.jpg", 8.1, 3.3, 3.4, "หน้าจอมือถือ", 700 / 1453);
  T(s, "สาธิต · ข้อดี · ความเสี่ยง · ทำไม Web App\nDemo · Benefits · Risk · Why a Web App", { x: MX, y: 5.15, w: 6.6, h: 0.8, fontSize: 14, color: "B8C4E0", lineSpacingMultiple: 1.25 });
  T(s, "AISIN  ·  2569", { x: MX, y: 6.6, w: 6, h: 0.35, fontSize: 12, color: "B8C4E0" });


  // ════════ P ปัญหาเดิม ════════
  s = pres.addSlide({ masterName: "Content" });
  head(s, "ปัญหาของการตรวจแบบเดิม  ·  THE PROBLEM", "ข้อมูลมีอยู่แล้ว แต่ไปถึงคนตัดสินใจช้าเกินไป");
  [[I.pen_o, "จดด้วยมือ แล้วคีย์ซ้ำ", "ตัวเลขอ่านยาก คีย์ผิด เสียเวลาทำเอกสาร"],
   [I.clock_o, "รู้ว่าขาดตรวจ เมื่อสายไปแล้ว", "ไม่มีใครเห็นว่าจุดไหนยังไม่ได้ตรวจ จนสิ้นวันหรือสิ้นเดือน"],
   [I.alert_o, "ค่าผิดปกติ ไม่มีใครเห็นทันที", "ค่าเกินเกณฑ์อยู่ในแฟ้ม หัวหน้ารู้เมื่อเครื่องมีปัญหาแล้ว"],
   [I.folder_o, "ค้นย้อนหลังและทำรายงานนาน", "ต้องเปิดแฟ้มทีละเดือน เพื่อหาหลักฐานหรือแนวโน้ม"]].forEach(([ic, h1, d1], i) => {
    const w = 2.83, g = 0.2, x = MX + i * (w + g), y = 2.15;
    card(s, x, y, w, 3.55, { fill: C.background1, line: "D5DCEB", shadow: true });
    num(s, x + w - 0.62, y + 0.22, 0.4, i + 1, C.background2, C.text2, 12);
    bubble(s, x + 0.3, y + 0.35, 0.95, ic, "FDEBD8");
    T(s, h1, { x: x + 0.3, y: y + 1.5, w: w - 0.55, h: 0.8, fontSize: 17, bold: true, color: C.text2, valign: "middle" });
    T(s, d1, { x: x + 0.3, y: y + 2.35, w: w - 0.55, h: 1.0, fontSize: 13.5, color: C.accent5 });
  });
  takeaway(s, "โจทย์: ทำให้ผลตรวจไปถึงคนที่ต้องรู้ ภายในไม่กี่นาที ไม่ใช่หลายวัน", C.accent2);

  // ════════ V1 ตัวคั่น: สาธิตการใช้งาน ════════
  s = pres.addSlide({ masterName: "Dark" });
  head(s, "สาธิตการใช้งานเบื้องต้น  ·  LIVE DEMO", "หนึ่งรอบการตรวจ จากหน้างาน ถึงรายงานประจำเดือน");
  [[I.qr_w, "ช่างตรวจที่หน้างาน", "สแกน QR · กรอก · ส่งผล"], [I.monitor_w, "หัวหน้างาน", "ภาพรวมทุกโรงงาน"], [I.bell_w, "แจ้งเตือน → แก้ไข", "รับทราบ · มอบหมาย · CAPA"],
   [I.file_w, "อนุมัติ · รายงานประจำเดือน", "ลงนาม · PDF / Excel"]].forEach(([ic, h1, d1], i) => {
    const w = 2.8, g = 0.31, x = MX + i * (w + g), y = 2.6;
    s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y, w, h: 2.6, rectRadius: 0.12, fill: { color: "1E3A8A" }, line: { color: "3B5BB5", width: 0.75 }, objectName: nm("step") });
    num(s, x + 0.18, y + 0.18, 0.45, i + 1, "93C5FD", C.text2, 14);
    bubble(s, x + (w - 0.85) / 2, y + 0.45, 0.85, ic, C.accent1);
    T(s, h1, { x: x + 0.1, y: y + 1.45, w: w - 0.2, h: 0.5, fontSize: 16, bold: true, color: C.background1, align: "center", valign: "middle" });
    T(s, d1, { x: x + 0.12, y: y + 1.95, w: w - 0.24, h: 0.5, fontSize: 12.5, color: "B8C4E0", align: "center" });
    if (i < 3) arrowR(s, x + w + 0.03, y + 1.3, g - 0.06, "93C5FD");
  });

  // ════════ V2 แอปมือถือ ใช้ได้แม้ไม่มีสัญญาณ ════════
  s = pres.addSlide({ masterName: "Content" });
  head(s, "สาธิตการใช้งาน  ·  แอปมือถือ  ·  MOBILE APP", "แอป E-Check ใช้งานได้แม้จุดตรวจไม่มีสัญญาณ");
  phone(s, "app_login.jpg", MX + 0.08, 2.05, 3.95, "แอป E-Check: หน้าเข้าสู่ระบบ", 400 / 833);
  phone(s, "app_scan.jpg", MX + 2.2, 2.05, 3.95, "แอป E-Check: สแกน QR ด้วยกล้องสด", 390 / 812);
  phone(s, "app_home.jpg", MX + 4.32, 2.05, 3.95, "แอป E-Check: หน้าหลัก", 700 / 1435);
  [[I.wifi_w, "ไม่มีสัญญาณก็ตรวจได้", "งานและแบบฟอร์มเก็บไว้ในเครื่อง ส่งผลตรวจเองเมื่อกลับมาต่อ Wi-Fi แม้ปิดแอป"],
   [I.qr_w, "สแกน QR ด้วยกล้องสด", "อ่าน QR ที่เครื่องจักรได้ทันที ไม่ต้องใช้อินเทอร์เน็ต"],
   [I.eye_w, "ภาพรวมล่าสุดในมือถือ", "ดูผลการตรวจล่าสุดของทุกพื้นที่ พร้อมบอกเวลาของข้อมูล"],
   [I.shield_w, "ควบคุมเครื่องที่ใช้ได้", "ล็อกอินรายเครื่อง ผู้ดูแลยกเลิกสิทธิ์เครื่องที่หายได้ทันที"]].forEach(([ic, h1, d1], i) => {
    const x = 7.05, y = 2.1 + i * 1.0;
    bubble(s, x, y, 0.66, ic, C.text2);
    T(s, h1, { x: x + 0.85, y: y - 0.04, w: 4.8, h: 0.4, fontSize: 16, bold: true, color: C.text2 });
    T(s, d1, { x: x + 0.85, y: y + 0.36, w: 4.8, h: 0.55, fontSize: 13, color: C.accent5 });
  });
  takeaway(s, "หน้างานที่อับสัญญาณ ไม่ใช่ข้อจำกัดของการตรวจอีกต่อไป", C.accent3);


  // ════════ B ข้อดีของระบบ ════════
  s = pres.addSlide({ masterName: "Content" });
  head(s, "ข้อดีของระบบ  ·  BENEFITS", "ตรวจครบ รู้เร็ว แก้ไขได้จริง และมีหลักฐานทุกขั้น");
  [[I.check_w, "ข้อมูลถูกต้อง ไม่คีย์ซ้ำ", "บันทึกที่จุดตรวจครั้งเดียว ระบบเทียบเกณฑ์ให้ทันที", C.accent3],
   [I.bell_w, "รู้ปัญหาภายในไม่กี่นาที", "ค่า NG แจ้งเตือนหัวหน้าทันที ไม่มีผู้รับทราบจะส่งต่อขั้นถัดไป", C.accent2],
   [I.wrench_w, "ปิดงานแก้ไขได้จริง", "มอบหมาย · CAPA · รูปก่อน/หลัง · ติดตามจนปิดงาน", C.accent1],
   [I.eye_w, "เห็นทุกพื้นที่ในหน้าเดียว", "ตรวจแล้ว · ค้างตรวจ · คุณภาพ ของทุกโรงงานแบบเรียลไทม์", C.accent6],
   [I.file_w, "รายงานพร้อมใช้ทันที", "รายงานวัน / สัปดาห์ / เดือน เป็น PDF หรือ Excel ในคลิกเดียว", C.text2],
   [I.shield_w, "หลักฐานพร้อมตรวจ ISO", "ลงนามอิเล็กทรอนิกส์ · บันทึกเวลา ผู้ตรวจ และรูปถ่ายทุกครั้ง", C.accent4]].forEach(([ic, h1, d1, col], i) => {
    const c2 = i % 3, r2 = Math.floor(i / 3), w = 3.9, x = MX + c2 * (w + 0.2), y = 2.05 + r2 * 2.05;
    card(s, x, y, w, 1.85, { fill: C.background1, line: "D5DCEB", shadow: true });
    bubble(s, x + 0.25, y + 0.3, 0.75, ic, col);
    T(s, h1, { x: x + 1.2, y: y + 0.22, w: w - 1.35, h: 0.75, fontSize: 16, bold: true, color: C.text2, valign: "middle" });
    T(s, d1, { x: x + 1.2, y: y + 0.98, w: w - 1.35, h: 0.8, fontSize: 13, color: C.accent5 });
  });
  takeaway(s, "จากกระดาษที่รอหลายวัน สู่ข้อมูลที่ใช้ตัดสินใจได้ทันที", C.accent3);

  // ════════ V3 การประเมินความเสี่ยง ════════
  s = pres.addSlide({ masterName: "Content" });
  head(s, "การประเมินความเสี่ยงด้านการใช้งาน  ·  RISK ASSESSMENT", "ความเสี่ยงที่พิจารณา และมาตรการรองรับที่มีในระบบ");
  const lv = (t) => ({ text: t, options: { bold: true, align: "center", color: C.background1, fill: { color: t === "สูง" ? "C2410C" : t === "กลาง" ? "D97706" : "15803D" } } });
  const hd = (t) => ({ text: t, options: { bold: true, color: C.background1, fill: { color: C.text2 }, align: "center" } });
  const risks = [
    ["เซิร์ฟเวอร์ขัดข้อง / ไฟดับ", "สูง", "แอปมือถือตรวจต่อได้ (เก็บในเครื่อง ส่งภายหลัง) · สำรองฐานข้อมูลอัตโนมัติ", "ต่ำ"],
    ["จุดตรวจไม่มีสัญญาณ Wi-Fi", "สูง", "แอป E-Check ทำงานออฟไลน์ · ส่งผลเองเมื่อกลับมามีสัญญาณ", "ต่ำ"],
    ["กรอกผิดเครื่อง / ค่าผิด", "กลาง", "สแกน QR เปิดใบตรวจถูกเครื่อง · เทียบเกณฑ์ทันที · NG บังคับหมายเหตุ + รูป", "ต่ำ"],
    ["ไม่ได้ตรวจจริงที่หน้างาน", "กลาง", "QR จุดตรวจ · รูปถ่าย · บันทึกเวลาและผู้ตรวจทุกครั้ง", "ต่ำ"],
    ["ผู้ไม่มีสิทธิ์เข้าถึงข้อมูล", "กลาง", "ล็อกอินตามบทบาท · ยกเลิกสิทธิ์รายเครื่อง · บันทึกประวัติการแก้ไข", "ต่ำ"],
    ["มือถือ / แท็บเล็ตสูญหาย", "กลาง", "ผู้ดูแลยกเลิกสิทธิ์เครื่องได้ทันที · ไม่ต้องเปลี่ยนรหัสผ่านทั้งระบบ", "ต่ำ"],
    ["ข้อมูล SCADA ไม่เข้า", "กลาง", "หน้าวินิจฉัยแหล่งข้อมูล · แจ้งเมื่อค่าไม่เข้า · กรอกเองได้", "ต่ำ"],
    ["พึ่งพาผู้พัฒนาคนเดียว", "กลาง", "คู่มือมีภาพประกอบ · ทดสอบอัตโนมัติ 799 ข้อทุกเวอร์ชัน · บันทึกการเปลี่ยนแปลง", "กลาง"],
  ];
  const rows = [[hd("ความเสี่ยง"), hd("ระดับก่อนมีมาตรการ"), hd("มาตรการรองรับในระบบ"), hd("ระดับคงเหลือ")]];
  risks.forEach(([r, a, m, b], i) => rows.push([
    { text: r, options: { bold: true, color: C.text2, fill: { color: i % 2 ? C.background1 : C.background2 } } }, lv(a),
    { text: m, options: { color: C.text1, fill: { color: i % 2 ? C.background1 : C.background2 } } }, lv(b)]));
  s.addTable(rows, { x: MX, y: 1.95, w: CW, colW: [3.0, 1.55, 6.15, 1.43], rowH: 0.47, fontSize: 12.5, valign: "middle", margin: [0, 0.12, 0, 0.12],
    border: { type: "solid", pt: 0.75, color: "D5DCEB" }, objectName: "ตารางประเมินความเสี่ยง" });
  takeaway(s, "ความเสี่ยงหลัก (ระบบล่ม · ไม่มีสัญญาณ · ตรวจไม่จริง) ลดลงด้วยกลไกที่อยู่ในระบบแล้ว");

  // ════════ V4 ทำไมเลือก Web App ════════
  s = pres.addSlide({ masterName: "Content" });
  head(s, "ทำไมเลือกพัฒนาเป็น Web App  ·  WHY A WEB APP", "เปิดใช้ได้ทุกเครื่อง ดูแลที่จุดเดียว ข้อมูลอยู่ในโรงงาน");
  [[I.monitor_w, "ไม่ต้องติดตั้งบนคอมพิวเตอร์", "เปิดผ่านเบราว์เซอร์ได้ทันที ทั้งคอม แท็บเล็ต และมือถือ"],
   [I.rotate_w, "อัปเดตที่เซิร์ฟเวอร์เครื่องเดียว", "ทุกเครื่องได้เวอร์ชันใหม่พร้อมกัน แอปมือถือรับหน้าจอใหม่เอง"],
   [I.server_w, "ข้อมูลอยู่ในเครือข่ายโรงงาน", "ไม่ส่งข้อมูลออกนอกบริษัท ใช้งานได้แม้ไม่มีอินเทอร์เน็ต"],
   [I.link_w, "เชื่อมระบบเดิมได้โดยตรง", "อ่าน SCADA · เปิดงานใน UT-CMMS · ล็อกอินเดียวกัน"],
   [I.coins_w, "ไม่มีค่าไลเซนส์รายผู้ใช้", "เพิ่มผู้ใช้ เครื่องจักร และพื้นที่ได้ไม่จำกัด"],
   [I.target_w, "ออกแบบตามงานจริง", "ปรับตามเสียงหน้างานได้เร็ว ทุกเวอร์ชันผ่านการทดสอบอัตโนมัติ"]].forEach(([ic, h1, d1], i) => {
    const col = i % 3, row = Math.floor(i / 3), w = 3.9, x = MX + col * (w + 0.2), y = 2.05 + row * 2.05;
    card(s, x, y, w, 1.85, { fill: C.background1, line: "D5DCEB", shadow: true });
    bubble(s, x + 0.25, y + 0.3, 0.75, ic, C.accent1);
    T(s, h1, { x: x + 1.2, y: y + 0.22, w: w - 1.35, h: 0.75, fontSize: 16, bold: true, color: C.text2, valign: "middle" });
    T(s, d1, { x: x + 1.2, y: y + 0.98, w: w - 1.35, h: 0.8, fontSize: 13, color: C.accent5 });
  });
  takeaway(s, "Web App + แอปมือถือ = ใช้ได้ทุกที่ในโรงงาน ดูแลง่าย และต้นทุนต่ำ");

  // ════════ V5 ทำไมไม่ใช้ O365 ════════
  s = pres.addSlide({ masterName: "Content" });
  head(s, "ทำไมไม่ใช้ Microsoft 365  ·  WHY NOT MICROSOFT 365", "เปรียบเทียบสำหรับงานตรวจเช็คเครื่องจักรในโรงงาน");
  const ok = (t) => ({ text: "✓ " + t, options: { color: C.accent3, bold: true } });
  const ng = (t) => ({ text: "△ " + t, options: { color: "B45309" } });
  const crit = (t, i) => ({ text: t, options: { bold: true, color: C.text2, fill: { color: i % 2 ? C.background1 : C.background2 } } });
  const cmp = [
    ["ใช้งานในพื้นที่ไม่มีอินเทอร์เน็ต", ok("ทำงานในเครือข่ายโรงงาน + แอปออฟไลน์"), ng("เป็นบริการคลาวด์ ต้องต่ออินเทอร์เน็ต")],
    ["ยืนยันว่าตรวจที่เครื่องจริง", ok("สแกน QR จุดตรวจ · รูปถ่าย · เวลา"), ng("ต้องพัฒนา Power Apps เพิ่ม")],
    ["ตัดสิน OK / NG ตามเกณฑ์ทันที", ok("มีในระบบ บังคับหมายเหตุ + รูปเมื่อ NG"), ng("ต้องสร้างสูตร / Flow เอง")],
    ["ดึงค่าจาก SCADA ในโรงงาน", ok("อ่านฐานข้อมูล SCADA ได้โดยตรง"), ng("ต้องมี Data Gateway + ไลเซนส์ Premium")],
    ["แจ้งเตือนเป็นลำดับขั้น + งานแก้ไข", ok("L1→L2→L3 · CAPA · เปิดงาน UT-CMMS"), ng("ต้องสร้าง Power Automate หลายชุด")],
    ["แนวโน้ม · SPC · Cpk · รายงาน", ok("คำนวณอัตโนมัติ · PDF / Excel"), ng("ต้องทำใน Excel / Power BI เพิ่ม")],
  ];
  const crows = [[hd("หัวข้อ"), hd("E-Checksheet"), hd("Microsoft 365")]];
  cmp.forEach(([c, a, b], i) => crows.push([crit(c, i), { ...a, options: { ...a.options, fill: { color: i % 2 ? C.background1 : C.background2 } } }, { ...b, options: { ...b.options, fill: { color: i % 2 ? C.background1 : C.background2 } } }]));
  s.addTable(crows, { x: MX, y: 1.95, w: CW, colW: [3.55, 4.4, 4.18], rowH: 0.53, fontSize: 13, valign: "middle", margin: [0, 0.14, 0, 0.14],
    border: { type: "solid", pt: 0.75, color: "D5DCEB" }, objectName: "ตารางเปรียบเทียบ M365" });
  takeaway(s, "M365 เหมาะกับงานเอกสารทั่วไป และยังใช้ร่วมกันได้: ส่งออก Excel · แจ้งเตือนผ่าน Teams / อีเมล", C.accent3);

  // ════════ V6 ปิดท้าย ════════
  s = pres.addSlide({ masterName: "Dark" });
  head(s, "สรุป  ·  SUMMARY", "E-Checksheet: ตรวจครบ · รู้เร็ว · แก้ไขได้จริง · ใช้ได้ทุกที่ในโรงงาน");
  [["สาธิต", "สแกน QR → กรอก → ส่ง · หัวหน้าเห็นทันที · แจ้งเตือนและติดตามงานแก้ไข · รายงานพร้อมใช้"],
   ["ข้อดี", "ข้อมูลถูกต้อง ไม่คีย์ซ้ำ · รู้ปัญหาภายในนาที · ปิดงานแก้ไขได้จริง · รายงานพร้อมตรวจ ISO"],
   ["ความเสี่ยง", "ระบบล่ม ไม่มีสัญญาณ ตรวจไม่จริง — มีมาตรการรองรับอยู่ในระบบแล้ว"],
   ["ทำไม Web App", "ใช้ได้ทุกเครื่อง ดูแลจุดเดียว ข้อมูลอยู่ในโรงงาน เชื่อมระบบเดิม ไม่มีค่าไลเซนส์"]].forEach(([k, t], i) => {
    const y = 2.1 + i * 1.02;
    s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x: MX, y, w: CW, h: 0.86, rectRadius: 0.08, fill: { color: "1E3A8A" }, line: { color: "2E4FA8", width: 0.75 }, objectName: nm("sum") });
    T(s, k, { x: MX + 0.3, y, w: 2.2, h: 0.86, fontSize: 18, bold: true, color: "93C5FD", valign: "middle" });
    T(s, t, { x: MX + 2.55, y, w: CW - 2.85, h: 0.86, fontSize: 15.5, color: C.background1, valign: "middle" });
  });
  T(s, "ขอบคุณครับ", { x: MX, y: 6.35, w: CW, h: 0.5, fontSize: 22, bold: true, color: C.background1, align: "center", valign: "middle" });

  await pres.writeFile({ fileName: OUT });
  await applyTheme(OUT, THEME);
  await thaiFonts(OUT, THEME.headFontFace);
  console.log("wrote", OUT);
})().catch((e) => { console.error(e); process.exit(1); });
