var CHECK = null;
// DX Champion — A3 Summary Board · หัวข้อ E-Checksheet (ตัวเลขผลลัพธ์เว้นไว้ "—" ให้กรอกข้อมูลจริง — ไม่แต่งตัวเลข)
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
const OUT = path.join(__dirname, "DX_Champion_E-Checksheet_A3.pptx");

const THEME = {
  name: "DX Champion A3", headFontFace: "Tahoma", bodyFontFace: "Tahoma",
  colors: { dk1: "002060", lt1: "FFFFFF", dk2: "163E64", lt2: "E8F1FB", accent1: "0464FB", accent2: "C00000", accent3: "2E8B3A",
    accent4: "F59E0B", accent5: "5B6782", accent6: "1F5BC4", hlink: "0464FB", folHlink: "5B6782" },
};
const NAVY = "163E64", INK = "002060", BRIGHT = "0464FB", RED = "C00000", GREEN = "2E8B3A", MUTED = "5B6782";
const PINK = "FFE7E7", LGREEN = "EEFAEA", LBLUE = "F5F9FD", MBLUE = "DFECF9", BGREEN = "E7F7E1", SLIDEBG = "E8F1FB";

function pick(...n) { for (const k of n) if (Lu[k]) return Lu[k]; throw new Error("icon " + n); }
async function icon(names, color, px = 256) {
  const svg = RDS.renderToStaticMarkup(React.createElement(pick(...names), { color: "#" + color, size: px, strokeWidth: 2.1 }));
  return "image/png;base64," + (await sharp(Buffer.from(svg)).resize(px, px).png().toBuffer()).toString("base64");
}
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
  const N = {
    alert: ["LuTriangleAlert", "LuAlertTriangle"], check: ["LuCircleCheck", "LuCheckCircle"], qr: ["LuQrCode"], phone: ["LuSmartphone"],
    bell: ["LuBellRing", "LuBell"], file: ["LuFileText"], wrench: ["LuWrench"], monitor: ["LuMonitor"], target: ["LuTarget"], users: ["LuUsers"],
    clock: ["LuClock"], coins: ["LuCoins"], pen: ["LuPencilLine"], folder: ["LuFolderSearch"], eye: ["LuEye"], zap: ["LuZap"],
    chart: ["LuChartColumn", "LuBarChart3"], db: ["LuDatabase"], book: ["LuBookOpen"], search: ["LuSearch"], map: ["LuMap"], layers: ["LuLayers"],
    gauge: ["LuGauge"], wifi: ["LuWifiOff"], shield: ["LuShieldCheck"], trend: ["LuTrendingDown"], leaf: ["LuLeaf"], image: ["LuImage"],
    list: ["LuListChecks"], cal: ["LuCalendarRange", "LuCalendar"], arrowD: ["LuArrowDown"], flag: ["LuFlag"],
  };
  const W = {}, B = {};
  for (const [k, n] of Object.entries(N)) { W[k] = await icon(n, "FFFFFF"); B[k] = await icon(n, INK); }
  CHECK = await icon(N.check, GREEN);
  const REDALERT = await icon(N.alert, RED);
  // ไอคอนบนวงกลมขาวของหัวกรอบ: ใช้สีเข้ม (แดง = ปัญหา · เขียว = แก้ไข/ประโยชน์ · น้ำเงิน = อื่น ๆ)
  const frameIcon = (ic) => { const k = Object.keys(W).find((n) => W[n] === ic); return k === "alert" ? REDALERT : k === "check" ? CHECK : k ? B[k] : ic; };

  const pres = new pptxgen();
  pres.layout = "LAYOUT_WIDE";
  pres.theme = { headFontFace: "Tahoma", bodyFontFace: "Tahoma" };
  pres.title = "DX Champion — E-Checksheet (A3 Summary Board)";
  pres.author = "ฝ่าย Utility";
  const SW = 13.333, M = 0.25;

  pres.defineSlideMaster({
    title: "A3 Board", background: { color: SLIDEBG },
    objects: [
      { image: { path: IMG("header.png"), x: 0, y: 0, w: SW, h: 0.85 } },
      { rect: { x: 0.22, y: 0.14, w: 1.55, h: 0.57, fill: { color: "FFFFFF" }, rectRadius: 0.08 } },
      { image: { path: IMG("aisin-logo.png"), x: 0.32, y: 0.2, w: 1.35, h: 1.35 * 96 / 491 + 0.0 } },
      { placeholder: { options: { name: "title", type: "title", x: 1.95, y: 0.08, w: 11.15, h: 0.7, fontSize: 24, bold: true, color: "FFFFFF", align: "left", valign: "middle", margin: 0 }, text: "" } },
    ],
    slideNumber: { x: 12.78, y: 7.24, w: 0.4, h: 0.2, fontSize: 8, color: MUTED, align: "right", margin: 0 },
  });

  let oid = 0; const nm = (s) => `${s}-${++oid}`;
  const T = (s, text, o) => s.addText(text, { isTextBox: true, margin: 0, valign: "top", fontSize: 10, color: INK, fontFace: "Tahoma", objectName: nm("text"), ...o });
  const rr = (s, x, y, w, h, fill, line, r = 0.1, extra = {}) => s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y, w, h, rectRadius: r, fill: { color: fill }, line: { color: line || fill, width: 0.75 }, objectName: nm("box"), ...extra });
  function circ(s, x, y, d, fill, img, pad = 0.52) {
    s.addShape(pres.shapes.OVAL, { x, y, w: d, h: d, fill: { color: fill }, line: { color: fill, width: 0.5 }, objectName: nm("icon-bg") });
    if (img) { const p = d * pad; s.addImage({ data: img, x: x + (d - p) / 2, y: y + (d - p) / 2, w: p, h: p, objectName: nm("icon") }); }
  }
  function numc(s, x, y, d, n, fill) {
    s.addShape(pres.shapes.OVAL, { x, y, w: d, h: d, fill: { color: fill }, line: { color: fill, width: 0.5 }, objectName: nm("num") });
    T(s, String(n), { x, y, w: d, h: d, fontSize: 9.5, bold: true, color: "FFFFFF", align: "center", valign: "middle" });
  }
  // กรอบ + แถบหัวกรอบ (มุมมน) — kind: navy | red | green
  function frame(s, x, y, w, h, fill, title, ic, kind = "navy", sub) {
    rr(s, x, y, w, h, fill, kind === "red" ? "F2B8B8" : kind === "green" ? "B7DFAA" : "BFD3EA", 0.1);
    const hc = kind === "red" ? RED : kind === "green" ? GREEN : NAVY;
    const tw = Math.min(w - 0.2, 0.7 + title.length * 0.115 + (sub ? sub.length * 0.085 + 0.15 : 0));
    rr(s, x + 0.1, y + 0.08, tw, 0.36, hc, hc, 0.18);
    circ(s, x + 0.14, y + 0.11, 0.3, "FFFFFF", null);
    s.addImage({ data: frameIcon(ic), x: x + 0.18, y: y + 0.15, w: 0.22, h: 0.22, objectName: nm("frame-icon") });
    T(s, [{ text: title, options: { bold: true, fontSize: 14 } }, ...(sub ? [{ text: "  " + sub, options: { fontSize: 10, bold: true } }] : [])],
      { x: x + 0.52, y: y + 0.08, w: tw - 0.5, h: 0.36, color: "FFFFFF", valign: "middle" });
  }
  const blankNote = (s, x, y, w) => T(s, "* ช่อง “—” = รอใส่ตัวเลขจริง", { x, y, w, h: 0.2, fontSize: 8, italic: true, color: MUTED, align: "right" });
  function arrowR(s, x, y, w, color = BRIGHT, width = 2.25) { s.addShape(pres.shapes.LINE, { x, y, w, h: 0, line: { color, width, endArrowType: "triangle" }, objectName: nm("arrow") }); }
  function arrowD(s, x, y, h, color = BRIGHT) { s.addShape(pres.shapes.LINE, { x, y, w: 0, h, line: { color, width: 2.25, endArrowType: "triangle" }, objectName: nm("arrow") }); }
  function bigArrow(s, x, y, w, h) { s.addShape(pres.shapes.RIGHT_ARROW, { x, y, w, h, fill: { color: BRIGHT }, line: { color: BRIGHT, width: 0.5 }, objectName: nm("big-arrow") }); }
  function shot(s, file, x, y, w, h, alt) {
    rr(s, x - 0.03, y - 0.03, w + 0.06, h + 0.06, "FFFFFF", "C9D6E8", 0.04);
    s.addImage({ path: IMG(file), x, y, w, h, objectName: nm("screenshot"), altText: alt, sizing: { type: "cover", w, h } });
  }
  function phone(s, file, x, y, h, ratio, alt) {
    const w = h * ratio;
    rr(s, x - 0.04, y - 0.04, w + 0.08, h + 0.08, "1F2937", "1F2937", 0.1);
    s.addImage({ path: IMG(file), x, y, w, h, objectName: nm("phone"), altText: alt });
    return w;
  }
  const bullets = (items, o = {}) => items.map((t, k) => ({ text: t, options: { bullet: o.num ? { type: "number" } : true, breakLine: k < items.length - 1, ...o.run } }));
  // การ์ดตัวเลขเด่น (ค่า "—" = ยังไม่มีข้อมูลจริง)
  function stat(s, x, y, w, h, ic, label, value, unit) {
    rr(s, x, y, w, h, "FFFFFF", "BFD3EA", 0.08);
    circ(s, x + 0.1, y + 0.1, 0.4, BRIGHT, ic);
    T(s, label, { x: x + 0.56, y: y + 0.06, w: w - 0.62, h: 0.48, fontSize: 9, bold: true, color: INK, valign: "middle" });
    T(s, [{ text: value, options: { fontSize: 16, bold: true, color: BRIGHT } }, { text: unit ? "  " + unit : "", options: { fontSize: 9, color: MUTED } }],
      { x: x + 0.1, y: y + 0.56, w: w - 0.2, h: h - 0.62, align: "center", valign: "middle" });
  }

  // ═══════════════ 1 ปก / ภาพรวมเป้าหมาย ═══════════════
  let s = pres.addSlide({ masterName: "A3 Board" });
  s.addText([{ text: "Target : ", options: { bold: true } }, { text: "(ระบุเป้าหมายของแผนก)", options: { bold: false, italic: true, color: "B8CBE6", fontSize: 18 } }], { placeholder: "title" });
  // ซ้าย: ตารางแผนงาน
  frame(s, M, 0.98, 7.55, 2.95, "FFFFFF", "แผนงาน DX", B.list, "navy", "Plan");
  const H = (t) => ({ text: t, options: { bold: true, color: "FFFFFF", fill: { color: NAVY }, align: "center" } });
  const Cl = (t, o = {}) => ({ text: t, options: { color: o.dim ? MUTED : INK, align: o.c ? "center" : "left", italic: !!o.dim, ...o } });
  const plan = [
    [H("No."), H("Area"), H("List"), H("ตัวเลขฐาน"), H("Forecast"), H("Idea"), H("KPI")],
    [Cl("1", { c: true }), Cl("Utility · ตรวจเช็คเครื่องจักร"), Cl("E-Checksheet ใบตรวจเช็คเครื่องจักรออนไลน์"), Cl("—", { c: true, dim: true }), Cl("—", { c: true, dim: true }),
      Cl("ใบตรวจบนมือถือ + แจ้งเตือนอัตโนมัติ + เชื่อม SCADA / UT-CMMS"), Cl("เวลาจากพบค่าผิดปกติ ถึงหัวหน้างาน")],
    [Cl("2", { c: true }), Cl("Utility · พลังงาน"), Cl("Energy Data ระบบติดตามการใช้พลังงาน"), Cl("—", { c: true, dim: true }), Cl("—", { c: true, dim: true }),
      Cl("รวมข้อมูลมิเตอร์ทุก 15 นาที แยกรายหน่วยงาน เป็นบาท"), Cl("การใช้ไฟ (kWh) และค่าไฟต่อเดือน")],
  ];
  s.addTable(plan, { x: M + 0.12, y: 1.52, w: 7.31, colW: [0.42, 1.12, 1.6, 0.78, 0.74, 1.62, 1.03], rowH: [0.34, 0.95, 0.95], fontSize: 9, fontFace: "Tahoma",
    valign: "middle", margin: [0.03, 0.05, 0.03, 0.05], border: { type: "solid", pt: 0.5, color: "BFD3EA" }, fill: { color: "FFFFFF" }, objectName: "ตารางแผนงาน" });
  blankNote(s, M + 3.5, 3.72, 3.95);
  // ขวา: Road map (Gantt) FY26–FY30
  frame(s, 7.95, 0.98, 5.13, 2.95, "FFFFFF", "Road map", B.cal, "navy", "FY26–FY30");
  const gx = 8.07, gy = 1.52, lw = 1.68, cw = 0.53, stw = 0.62, rh = 0.32;
  const yrs = ["FY26", "FY27", "FY28", "FY29", "FY30"];
  rr(s, gx, gy, lw + cw * 5 + stw, rh, NAVY, NAVY, 0.04);
  T(s, "หัวข้อ", { x: gx, y: gy, w: lw, h: rh, fontSize: 9, bold: true, color: "FFFFFF", align: "center", valign: "middle" });
  yrs.forEach((y, i) => T(s, y, { x: gx + lw + i * cw, y: gy, w: cw, h: rh, fontSize: 9, bold: true, color: "FFFFFF", align: "center", valign: "middle" }));
  T(s, "Status", { x: gx + lw + 5 * cw, y: gy, w: stw, h: rh, fontSize: 9, bold: true, color: "FFFFFF", align: "center", valign: "middle" });
  [["1. E-Checksheet"], ["2. Energy Data"]].forEach(([t], k) => {
    ["Plan", "Actual"].forEach((pa, j) => {
      const y = gy + rh + (k * 2 + j) * 0.42;
      rr(s, gx, y + 0.02, lw + cw * 5 + stw, 0.38, j ? "F5F9FD" : "FFFFFF", "D6E2F1", 0.03);
      T(s, pa, { x: gx + lw - 0.5, y: y + 0.02, w: 0.46, h: 0.38, fontSize: 8, color: j ? GREEN : BRIGHT, bold: true, valign: "middle", align: "right" });
      for (let i = 1; i < 5; i++) s.addShape(pres.shapes.LINE, { x: gx + lw + i * cw, y: y + 0.06, w: 0, h: 0.3, line: { color: "D6E2F1", width: 0.5, dashType: "dash" }, objectName: nm("grid") });
    });
    const y0 = gy + rh + k * 2 * 0.42;
    rr(s, gx, y0 + 0.02, lw - 0.52, 0.8, "FFFFFF", "D6E2F1", 0.03);               // ช่องชื่อหัวข้อ (รวม 2 แถว)
    rr(s, gx + lw + 5 * cw, y0 + 0.02, stw, 0.8, "FFFFFF", "D6E2F1", 0.03);       // ช่องสถานะ (รวม 2 แถว)
    T(s, t, { x: gx + 0.06, y: y0 + 0.02, w: lw - 0.6, h: 0.8, fontSize: 8.5, bold: true, color: INK, valign: "middle" });
    T(s, "—", { x: gx + lw + 5 * cw, y: y0 + 0.02, w: stw, h: 0.8, fontSize: 10, color: MUTED, align: "center", valign: "middle" });
  });
  T(s, [{ text: "▬ ", options: { color: BRIGHT, bold: true } }, { text: "Plan   ", options: {} }, { text: "▬ ", options: { color: GREEN, bold: true } }, { text: "Actual   · ใส่ช่วงเวลาจริงของแต่ละหัวข้อ", options: {} }],
    { x: gx, y: 3.67, w: 4.9, h: 0.2, fontSize: 8, color: MUTED });
  // ขั้นตอนหลัก 3 ขั้น
  arrowD(s, 4.0, 3.96, 0.22); arrowD(s, 10.5, 3.96, 0.22);
  const steps = [[W.book, "เรียนรู้ DX", "เครื่องมือดิจิทัล · การเก็บและใช้ข้อมูล"], [W.search, "ค้นหาหัวข้อที่เหมาะสม", "งานที่ซ้ำ ช้า ใช้กระดาษ และมีผลต่อเครื่องจักร"], [W.map, "วางแผนปรับปรุงงาน", "กำหนดเป้าหมาย KPI และแผน Road map"]];
  steps.forEach(([ic, h1, d1], i) => {
    const w = 4.05, x = M + i * (w + 0.3), y = 4.22;
    rr(s, x, y, w, 0.72, NAVY, NAVY, 0.18);
    circ(s, x + 0.12, y + 0.11, 0.5, BRIGHT, ic);
    T(s, `${i + 1}. ${h1}`, { x: x + 0.72, y: y + 0.06, w: w - 0.82, h: 0.32, fontSize: 12, bold: true, color: "FFFFFF", valign: "middle" });
    T(s, d1, { x: x + 0.72, y: y + 0.38, w: w - 0.82, h: 0.28, fontSize: 9, color: "D6E4F5", valign: "middle" });
    if (i < 2) arrowR(s, x + w + 0.02, y + 0.36, 0.25);
  });
  // การ์ดหัวข้อ
  const topics = [[W.list, "หัวข้อที่ 1", "E-Checksheet ระบบตรวจเช็คเครื่องจักรออนไลน์", "เป้าหมายย่อย: ค่าผิดปกติถึงหัวหน้างานภายในนาที · ไม่ต้องคีย์ข้อมูลซ้ำ"],
    [W.zap, "หัวข้อที่ 2", "Energy Data ระบบติดตามการใช้พลังงาน", "เป้าหมายย่อย: เห็นการใช้ไฟรายหน่วยงานเป็นบาท · ลดการใช้ไฟช่วงไม่ผลิต"]];
  topics.forEach(([ic, no, name, goal], i) => {
    const w = 6.29, x = M + i * (w + 0.25), y = 5.12;
    rr(s, x, y, w, 1.35, "FFFFFF", "BFD3EA", 0.12);
    circ(s, x + 0.2, y + 0.25, 0.85, i ? GREEN : BRIGHT, ic);
    rr(s, x + 1.25, y + 0.17, 1.15, 0.3, i ? GREEN : BRIGHT, null, 0.15);
    T(s, no, { x: x + 1.25, y: y + 0.17, w: 1.15, h: 0.3, fontSize: 10, bold: true, color: "FFFFFF", align: "center", valign: "middle" });
    T(s, name, { x: x + 1.25, y: y + 0.52, w: w - 1.4, h: 0.36, fontSize: 13, bold: true, color: INK, valign: "middle" });
    T(s, goal, { x: x + 1.25, y: y + 0.9, w: w - 1.4, h: 0.36, fontSize: 9.5, color: MUTED, valign: "middle" });
  });
  rr(s, M, 6.68, SW - 2 * M, 0.5, NAVY, NAVY, 0.25);
  circ(s, M + 0.1, 6.73, 0.4, BRIGHT, W.target);
  T(s, [{ text: "เป้าหมาย:  ", options: { bold: true, fontSize: 13 } }, { text: "(ระบุเป้าหมายรวมของแผนก)", options: { italic: true, color: "B8CBE6", fontSize: 11 } }],
    { x: M + 0.62, y: 6.68, w: 11.9, h: 0.5, color: "FFFFFF", valign: "middle" });

  // ═══════════════ 2 หัวข้อที่ 1: E-Checksheet (A3 Summary) ═══════════════
  s = pres.addSlide({ masterName: "A3 Board" });
  s.addText("หัวข้อที่ 1 : E-Checksheet ระบบตรวจเช็คเครื่องจักรออนไลน์", { placeholder: "title" });
  // แถว 1 ซ้าย: ปัญหา
  frame(s, M, 0.97, 6.18, 2.25, PINK, "ปัญหา", W.alert, "red", "[ก่อนการแก้ไข]");
  const probs = ["จดค่าในใบตรวจกระดาษ แล้วต้องคีย์ลง Excel ซ้ำ", "ไม่รู้ว่ารอบไหนขาดตรวจ จนถึงวันรวบรวมแฟ้ม", "ค่าเกินเกณฑ์อยู่ในแฟ้ม หัวหน้างานรู้ช้า", "แจ้งซ่อมต้องเขียนใบแยกอีกรอบ", "ค้นข้อมูลย้อนหลังและทำรายงานใช้เวลานาน"];
  probs.forEach((t, i) => {
    const y = 1.55 + i * 0.32;
    numc(s, M + 0.15, y + 0.02, 0.24, i + 1, RED);
    T(s, t, { x: M + 0.48, y, w: 3.95, h: 0.28, fontSize: 10, color: INK, valign: "middle" });
  });
  s.addImage({ path: IMG("stress.png"), x: M + 4.5, y: 1.42, w: 1.62, h: 1.62, objectName: "ภาพประกอบ: พนักงานเครียดกับเอกสาร", altText: "ภาพการ์ตูน: พนักงานเครียดกับกองเอกสาร" });
  bigArrow(s, 6.47, 1.9, 0.38, 0.42);
  // แถว 1 ขวา: แนวทางการแก้ไข (Flow)
  frame(s, 6.9, 0.97, 6.18, 2.25, LGREEN, "แนวทางการแก้ไข", W.check, "green", "[หลังการแก้ไข]");
  const flow = [[W.qr, "สแกน QR", "เปิดใบตรวจถูกเครื่องบนมือถือ"], [W.phone, "แอป E-Check", "กรอก ถ่ายรูป ใช้ได้แม้ไม่มีสัญญาณ"], [W.bell, "แจ้งเตือนอัตโนมัติ", "เทียบเกณฑ์ทันที L1→L2→L3"], [W.wrench, "UT-CMMS + รายงาน", "NG เปิดใบแจ้งซ่อมเอง · PDF/Excel"]];
  flow.forEach(([ic, h1, d1], i) => {
    const w = 1.36, x = 7.02 + i * (w + 0.13), y = 1.55;
    rr(s, x, y, w, 1.55, "FFFFFF", "B7DFAA", 0.12);
    circ(s, x + (w - 0.5) / 2, y + 0.1, 0.5, GREEN, ic);
    T(s, h1, { x: x + 0.05, y: y + 0.64, w: w - 0.1, h: 0.36, fontSize: 9.5, bold: true, color: INK, align: "center", valign: "middle" });
    T(s, d1, { x: x + 0.07, y: y + 1.0, w: w - 0.14, h: 0.5, fontSize: 8.5, color: MUTED, align: "center" });
    if (i < 3) arrowR(s, x + w + 0.01, y + 0.35, 0.11, GREEN, 1.75);
  });
  // แถว 2 ซ้าย: ตัวอย่างผลงาน
  frame(s, M, 3.32, 6.4, 1.98, LBLUE, "ตัวอย่างผลงาน", W.image, "navy", "Dashboard · หน้าจอระบบ");
  shot(s, "dash.jpg", M + 0.15, 3.85, 2.5, 1.1, "ภาพหน้าจอ: แดชบอร์ดภาพรวมการตรวจเช็ค");
  T(s, "แดชบอร์ดภาพรวมทุกโรงงาน สถานะรายพื้นที่", { x: M + 0.15, y: 4.98, w: 2.5, h: 0.28, fontSize: 8.5, color: MUTED, align: "center" });
  phone(s, "phone_fill.jpg", M + 2.95, 3.85, 1.38, 700 / 1453, "หน้าจอมือถือ: กรอกใบตรวจพร้อมเกณฑ์");
  phone(s, "phone_scan.jpg", M + 3.73, 3.85, 1.38, 700 / 1453, "หน้าจอมือถือ: สแกน QR ที่เครื่อง");
  T(s, bullets(["ใบตรวจบนมือถือ บอกเกณฑ์และค่าครั้งก่อนขณะกรอก", "สแกน QR เปิดใบตรวจถูกเครื่อง", "สถานะรอบตรวจ: รอตรวจ · เลยกำหนด · ขาดตรวจ"]),
    { x: M + 4.5, y: 3.85, w: 1.82, h: 1.4, fontSize: 8.5, color: INK, paraSpaceAfter: 3 });
  // แถว 2 ขวา: ฟังก์ชันสำคัญ (แจ้งเตือน)
  frame(s, 6.9 - 0.25 + 0.25, 3.32, 6.18, 1.98, LBLUE, "ฟังก์ชันสำคัญ", W.bell, "navy", "การแจ้งเตือน");
  shot(s, "alerts.jpg", 7.05, 3.85, 2.45, 1.38, "ภาพหน้าจอ: รายการแจ้งเตือน");
  [[B.bell, "L1 ทันที → หัวหน้างานของพื้นที่"], [B.clock, "L2 30 นาที → ผู้ดูแลระบบ · L3 120 นาที → ผู้จัดการ"], [B.wrench, "ผล NG → เปิดใบแจ้งซ่อม UT-CMMS อัตโนมัติ"], [B.users, "LINE · Telegram · Teams · อีเมล · กระดิ่งในระบบ"]].forEach(([ic, t], i) => {
    const y = 3.86 + i * 0.35;
    s.addImage({ data: ic, x: 9.65, y: y + 0.03, w: 0.22, h: 0.22, objectName: nm("li-icon") });
    T(s, t, { x: 9.95, y, w: 3.05, h: 0.3, fontSize: 9, color: INK, valign: "middle" });
  });
  // แถว 3: ผลลัพธ์ที่วัดได้
  frame(s, M, 5.4, 8.5, 1.98, MBLUE, "ผลลัพธ์ที่วัดได้", W.target, "navy", "[Measurable Result]");
  blankNote(s, M + 6.1, 5.48, 2.3);
  // กราฟ Before / After (รอข้อมูลจริง)
  rr(s, M + 0.12, 5.92, 2.7, 1.38, "FFFFFF", "BFD3EA", 0.08);
  T(s, "เวลาทำงาน Before / After", { x: M + 0.2, y: 5.95, w: 2.55, h: 0.22, fontSize: 9, bold: true, color: INK });
  s.addShape(pres.shapes.LINE, { x: M + 0.4, y: 7.0, w: 2.2, h: 0, line: { color: "9AA9C0", width: 1 }, objectName: nm("axis") });
  [["Before", RED, 0.62], ["After", BRIGHT, 1.7]].forEach(([t, c, dx]) => {
    s.addShape(pres.shapes.RECTANGLE, { x: M + dx, y: 6.25, w: 0.6, h: 0.75, fill: { color: "FFFFFF" }, line: { color: c, width: 1, dashType: "dash" }, objectName: nm("bar-placeholder") });
    T(s, "—", { x: M + dx, y: 6.25, w: 0.6, h: 0.75, fontSize: 14, bold: true, color: c, align: "center", valign: "middle" });
    T(s, t, { x: M + dx - 0.1, y: 7.03, w: 0.8, h: 0.22, fontSize: 8.5, color: INK, align: "center" });
  });
  rr(s, M + 1.38, 6.3, 0.42, 0.26, "FFF4D6", "F59E0B", 0.13);
  T(s, "ลด —%", { x: M + 1.3, y: 6.3, w: 0.58, h: 0.26, fontSize: 7.5, bold: true, color: "B45309", align: "center", valign: "middle" });
  stat(s, M + 2.95, 5.92, 1.75, 1.38, W.clock, "เวลาที่ลดลง", "—", "ชม./เดือน");
  stat(s, M + 4.8, 5.92, 1.75, 1.38, W.coins, "ประหยัดได้", "—", "บาท/ปี");
  rr(s, M + 6.65, 5.92, 1.72, 1.38, "FFFFFF", "BFD3EA", 0.08);
  circ(s, M + 6.75, 6.0, 0.36, BRIGHT, W.users);
  T(s, "ผู้ใช้งาน", { x: M + 7.17, y: 6.0, w: 1.15, h: 0.36, fontSize: 9, bold: true, color: INK, valign: "middle" });
  [["ช่างตรวจ", "—"], ["หัวหน้างาน", "—"], ["ผู้จัดการ", "—"]].forEach(([r, v], i) => {
    const y = 6.42 + i * 0.28;
    T(s, r, { x: M + 6.78, y, w: 0.95, h: 0.26, fontSize: 9, color: INK, valign: "middle" });
    T(s, [{ text: v, options: { bold: true, color: BRIGHT, fontSize: 12 } }, { text: " คน", options: { fontSize: 8.5, color: MUTED } }], { x: M + 7.7, y, w: 0.62, h: 0.26, align: "right", valign: "middle" });
  });
  // แถว 3 ขวา: ประโยชน์ที่ได้รับ
  frame(s, 8.95, 5.4, 4.13, 1.98, BGREEN, "ประโยชน์ที่ได้รับ", W.check, "green", "[Key Benefits]");
  const ben = ["กรอกครั้งเดียว ไม่คีย์ข้อมูลซ้ำ", "ค่าผิดปกติถึงหัวหน้างานทันที", "เปิดใบแจ้งซ่อมได้ทันทีเมื่อพบ NG", "รายงานและหลักฐาน Audit พร้อมใช้", "ช่างลดงานเอกสาร มีเวลาดูแลเครื่อง"];
  ben.forEach((t, i) => {
    const y = 5.92 + i * 0.28;
    s.addImage({ data: await_check(), x: 9.07, y: y + 0.04, w: 0.2, h: 0.2, objectName: nm("check") });
    T(s, t, { x: 9.34, y, w: 2.75, h: 0.28, fontSize: 9, color: INK, valign: "middle" });
  });
  s.addImage({ path: IMG("staff.png"), x: 12.12, y: 5.9, w: 0.9, h: 1.26, objectName: "ภาพการ์ตูน: พนักงาน AISIN", altText: "ภาพการ์ตูน: พนักงาน AISIN ชุดยูนิฟอร์มสีน้ำเงิน" });

  // ═══════════════ 3 หัวข้อที่ 2: Energy Data (รูปแบบระบบ/โปรเจกต์) ═══════════════
  s = pres.addSlide({ masterName: "A3 Board" });
  s.addText("หัวข้อที่ 2 : Energy Data ระบบติดตามการใช้พลังงาน", { placeholder: "title" });
  // ปัญหา (แถบแดง 1–5)
  frame(s, M, 0.97, 4.25, 2.95, PINK, "ปัญหา", W.alert, "red", "[ก่อนการแก้ไข]");
  const ep = ["อ่านค่ามิเตอร์ด้วยมือ ข้อมูลไม่ต่อเนื่อง", "ไม่เห็นการใช้ไฟรายหน่วยงาน / ไลน์", "ไม่รู้ว่าใช้ไฟช่วงไม่ผลิตไปเท่าไร", "รู้ค่าไฟเมื่อบิลมาถึง แก้ไม่ทัน", "ติดตามเป้าหมายลดพลังงานได้ยาก"];
  ep.forEach((t, i) => {
    const y = 1.55 + i * 0.46;
    rr(s, M + 0.12, y, 4.0, 0.38, "FFFFFF", "F2B8B8", 0.08);
    numc(s, M + 0.18, y + 0.06, 0.26, i + 1, RED);
    T(s, t, { x: M + 0.52, y, w: 3.55, h: 0.38, fontSize: 9.5, color: INK, valign: "middle" });
  });
  bigArrow(s, 4.55, 2.2, 0.32, 0.4);
  // แนวทางแก้ปัญหา: Flowchart Before เทียบ After
  frame(s, 4.92, 0.97, 8.16, 2.95, LGREEN, "แนวทางแก้ปัญหา", W.check, "green", "Problem (Before) → Solution (After)");
  const colB = [["เดินอ่านมิเตอร์ / จดกระดาษ", RED], ["คีย์ลง Excel รายวัน", RED], ["รวมยอดสิ้นเดือน", RED], ["รู้ผลเมื่อบิลค่าไฟมา", RED]];
  const colA = [["ดึงค่ามิเตอร์อัตโนมัติ ทุก 15 นาที", GREEN], ["แยกรายหน่วยงาน · ไลน์ · มิเตอร์", GREEN], ["คำนวณค่าไฟ TOU + เทียบเป้าหมาย", GREEN], ["เห็นทันที บนคอมและแอปมือถือ", GREEN]];
  [["Problem (Before)", colB, 5.08, "FFF1F1", RED], ["Solution (After)", colA, 9.12, "FFFFFF", GREEN]].forEach(([h1, col, x, fill, c]) => {
    rr(s, x, 1.52, 3.8, 0.3, c, c, 0.15);
    T(s, h1, { x, y: 1.52, w: 3.8, h: 0.3, fontSize: 10, bold: true, color: "FFFFFF", align: "center", valign: "middle" });
    col.forEach(([t], i) => {
      const y = 1.92 + i * 0.49;
      rr(s, x + 0.2, y, 3.4, 0.36, fill, c === RED ? "F2B8B8" : "B7DFAA", 0.18);
      T(s, t, { x: x + 0.25, y, w: 3.3, h: 0.36, fontSize: 9.5, color: INK, align: "center", valign: "middle" });
      if (i < 3) arrowD(s, x + 1.9, y + 0.37, 0.1, c);
    });
  });
  bigArrow(s, 8.93, 2.55, 0.17, 0.3);
  // Dashboard + แจ้งเตือน
  frame(s, M, 4.02, 6.4, 1.9, LBLUE, "Dashboard", W.monitor, "navy", "ภาพรวมพลังงาน");
  shot(s, "energy_ov.jpg", M + 0.15, 4.55, 1.72, 1.3, "ภาพหน้าจอ: ภาพรวมพลังงานรายหน่วยงาน");
  shot(s, "energy.jpg", M + 2.0, 4.55, 2.08, 1.3, "ภาพหน้าจอ: ทะเบียนมิเตอร์");
  T(s, bullets(["ใช้ไฟวันนี้ · kW ตอนนี้ · ค่าไฟ เทียบเมื่อวาน", "หน่วยงานของฉัน · เป้าหมายรายเดือน", "ใช้ไฟช่วงไม่ผลิต แสดงเป็นบาท"]), { x: M + 4.2, y: 4.55, w: 2.1, h: 1.32, fontSize: 8.5, color: INK, paraSpaceAfter: 3 });
  frame(s, 6.9, 4.02, 6.18, 1.9, LBLUE, "ระบบแจ้งเตือน", W.bell, "navy", "สรุปบนมือถือ");
  phone(s, "app_sum_energy.jpg", 7.08, 4.55, 1.3, 700 / 1458, "แอป E-Check: ภาพรวมพลังงาน");
  [[B.gauge, "สรุปเป็นข้อความ: ใช้ไฟมากกว่า / น้อยกว่าเมื่อวาน เพราะหน่วยงานไหน"], [B.alert, "มิเตอร์ที่ไม่ส่งข้อมูล / ค่าผิดปกติ ขึ้นเตือนให้ตรวจ"], [B.phone, "ดูภาพรวมล่าสุดบนมือถือได้แม้ไม่มีสัญญาณ"]].forEach(([ic, t], i) => {
    const y = 4.55 + i * 0.44;
    s.addImage({ data: ic, x: 7.85, y: y + 0.05, w: 0.22, h: 0.22, objectName: nm("li-icon") });
    T(s, t, { x: 8.15, y, w: 4.8, h: 0.4, fontSize: 9, color: INK, valign: "middle" });
  });
  // ตรวจสอบผลลัพธ์: ตารางก่อน/หลัง
  frame(s, M, 6.02, 6.4, 1.38, MBLUE, "ตรวจสอบผลลัพธ์", W.list, "navy", "[Check the results]");
  const th = (t) => ({ text: t, options: { bold: true, color: "FFFFFF", fill: { color: NAVY }, align: "center" } });
  const td = (t, o = {}) => ({ text: t, options: { color: o.dim ? MUTED : INK, italic: !!o.dim, align: o.c ? "center" : "left" } });
  s.addTable([
    [th("ลำดับ"), th("งาน"), th("ก่อน · เครื่องมือ"), th("หลัง · เครื่องมือ"), th("เวลา ก่อน"), th("เวลา หลัง (นาที)")],
    [td("1", { c: true }), td("เก็บค่ามิเตอร์"), td("เดินอ่าน + กระดาษ"), td("ดึงอัตโนมัติ"), td("—", { c: true, dim: true }), td("—", { c: true, dim: true })],
    [td("2", { c: true }), td("สรุปรายงาน"), td("Excel คีย์เอง"), td("หน้าภาพรวม / PDF"), td("—", { c: true, dim: true }), td("—", { c: true, dim: true })],
  ], { x: M + 0.12, y: 6.5, w: 4.95, colW: [0.45, 0.95, 1.1, 1.1, 0.6, 0.75], rowH: [0.26, 0.26, 0.26], fontSize: 8, fontFace: "Tahoma", valign: "middle",
    margin: [0.01, 0.04, 0.01, 0.04], border: { type: "solid", pt: 0.5, color: "BFD3EA" }, fill: { color: "FFFFFF" }, objectName: "ตารางก่อนหลัง" });
  rr(s, M + 5.17, 6.5, 1.1, 0.78, "FFFFFF", "BFD3EA", 0.08);
  T(s, "จำนวนขั้นตอน", { x: M + 5.17, y: 6.52, w: 1.1, h: 0.22, fontSize: 8, bold: true, color: INK, align: "center" });
  T(s, [{ text: "—", options: { color: RED } }, { text: " → ", options: { color: MUTED } }, { text: "—", options: { color: GREEN } }], { x: M + 5.17, y: 6.76, w: 1.1, h: 0.44, fontSize: 16, bold: true, align: "center", valign: "middle" });
  // การ์ดตัวเลขเด่น 4 ใบ + Key Benefits
  frame(s, 6.9, 6.02, 3.55, 1.38, MBLUE, "ตัวเลขเด่น", W.chart, "navy");
  [[W.zap, "kWh ลดลง", "—", "kWh/เดือน"], [W.coins, "ค่าไฟลดลง", "—", "บาท/เดือน"], [W.clock, "เวลาลดลง", "—", "ชม./เดือน"], [W.users, "ผู้ใช้งาน", "—", "คน"]].forEach(([ic, l, v, u], i) => {
    const w = 0.8, x = 7.0 + i * (w + 0.05), y = 6.48;
    rr(s, x, y, w, 0.84, "FFFFFF", "BFD3EA", 0.08);
    circ(s, x + 0.04, y + 0.05, 0.22, BRIGHT, ic);
    T(s, l, { x: x + 0.28, y: y + 0.03, w: w - 0.3, h: 0.27, fontSize: 7, bold: true, color: INK, valign: "middle" });
    T(s, v, { x, y: y + 0.3, w, h: 0.3, fontSize: 16, bold: true, color: BRIGHT, align: "center", valign: "middle" });
    T(s, u, { x, y: y + 0.6, w, h: 0.2, fontSize: 7, color: MUTED, align: "center", valign: "middle" });
  });
  frame(s, 10.55, 6.02, 2.53, 1.38, BGREEN, "Key Benefits", W.check, "green");
  ["เห็นการใช้ไฟทุก 15 นาที", "รู้ช่วงสูญเปล่าเป็นบาท", "ตั้งและติดตามเป้ารายหน่วยงาน"].forEach((t, i) => {
    const y = 6.5 + i * 0.27;
    s.addImage({ data: await_check(), x: 10.65, y: y + 0.04, w: 0.18, h: 0.18, objectName: nm("check") });
    T(s, t, { x: 10.88, y, w: 1.55, h: 0.27, fontSize: 8, color: INK, valign: "middle" });
  });
  s.addImage({ path: IMG("staff.png"), x: 12.42, y: 6.45, w: 0.62, h: 0.87, objectName: "ภาพการ์ตูน: พนักงาน AISIN", altText: "ภาพการ์ตูน: พนักงาน AISIN ชุดยูนิฟอร์มสีน้ำเงิน" });

  // ═══════════════ 4 สไลด์เสริม: ภาพหน้าจอระบบ ═══════════════
  s = pres.addSlide({ masterName: "A3 Board" });
  s.addText("หัวข้อที่ 1 : E-Checksheet — ภาพหน้าจอระบบ (เพิ่มเติม)", { placeholder: "title" });
  frame(s, M, 0.97, 7.55, 6.4, LBLUE, "หน้าจอบนคอมพิวเตอร์", W.monitor, "navy", "หัวหน้างาน / ผู้บริหาร");
  [["dash.jpg", "ภาพรวมการตรวจเช็คทุกโรงงาน"], ["alerts.jpg", "รายการแจ้งเตือน และสถานะการแก้ไข"], ["trends.jpg", "แนวโน้มรายเครื่อง · Cpk · Control Chart"], ["reports.jpg", "รายงาน PDF / Excel"]].forEach(([f, cap], i) => {
    const x = M + 0.18 + (i % 2) * 3.65, y = 1.55 + Math.floor(i / 2) * 2.9;
    shot(s, f, x, y, 3.5, 2.19, "ภาพหน้าจอ: " + cap);
    T(s, cap, { x, y: y + 2.25, w: 3.5, h: 0.3, fontSize: 10, color: INK, align: "center", bold: true });
  });
  frame(s, 7.95, 0.97, 5.13, 6.4, LBLUE, "แอป E-Check บนมือถือ", W.phone, "navy", "ช่างตรวจ");
  [["phone_home.jpg", "งานของฉัน", 700 / 1453], ["phone_fill.jpg", "กรอกใบตรวจ", 700 / 1453], ["app_scan.jpg", "สแกน QR ด้วยกล้องสด", 390 / 812]].forEach(([f, cap, r], i) => {
    const x = 8.15 + i * 1.65;
    phone(s, f, x, 1.6, 3.05, r, "หน้าจอมือถือ: " + cap);
    T(s, cap, { x: x - 0.12, y: 4.75, w: 1.6, h: 0.45, fontSize: 9.5, color: INK, align: "center", bold: true });
  });
  T(s, bullets(["ใช้งานได้แม้ไม่มีสัญญาณ ส่งผลตรวจเองเมื่อกลับมาต่อ Wi-Fi", "สแกน QR ด้วยกล้องสด อ่านจากจอคอมพิวเตอร์ได้", "ปุ่มย้อนกลับ / หน้าจอรองรับมือถือรุ่นใหม่", "ดูภาพรวมการตรวจและพลังงานล่าสุดในแอป"]),
    { x: 8.15, y: 5.35, w: 4.8, h: 1.9, fontSize: 10, color: INK, paraSpaceAfter: 5 });

  await pres.writeFile({ fileName: OUT });
  await applyTheme(OUT, THEME);
  await thaiFonts(OUT, "Tahoma");
  console.log("wrote", OUT);

  function await_check() { return CHECK; }
})().catch((e) => { console.error(e); process.exit(1); });

