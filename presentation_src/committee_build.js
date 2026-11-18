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
const OUT = path.join(__dirname, "E-Checksheet_Committee.pptx");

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
  pres.title = "E-Checksheet — ระบบตรวจเช็คเครื่องจักรและพลังงานแบบดิจิทัล";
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
      { placeholder: { options: { name: "kicker", type: "body", x: MX, y: 0.4, w: 5.6, h: 0.38, fontSize: 13, bold: true, color: C.accent1, align: "left", valign: "middle", margin: 0 }, text: "" } },
      { placeholder: { options: { name: "title", type: "title", x: MX, y: 0.85, w: CW, h: 0.95, fontSize: 30, bold: true, color: C.text2, align: "left", valign: "middle", margin: 0 }, text: "" } },
      { text: { text: "E-Checksheet  ·  ระบบตรวจเช็คเครื่องจักรและพลังงานแบบดิจิทัล", options: { x: MX, y: 7.02, w: 8, h: 0.3, fontSize: 10, color: C.accent5, margin: 0, valign: "middle" } } },
    ],
    slideNumber: { x: 12.1, y: 7.02, w: 0.63, h: 0.3, fontSize: 10, color: C.accent5, align: "right", margin: 0 },
  });
  pres.defineSlideMaster({
    title: "Dark", background: { color: C.text2 },
    margin: [0.5, 0.6, 0.6, 0.6],
    objects: [
      { placeholder: { options: { name: "kicker", type: "body", x: MX, y: 0.4, w: 5.6, h: 0.38, fontSize: 13, bold: true, color: "93C5FD", align: "left", valign: "middle", margin: 0 }, text: "" } },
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

  // ════════ 1 ปก ════════
  pres.addSection({ title: "เปิดเรื่อง" });
  let s = pres.addSlide({ masterName: "Cover", sectionTitle: "เปิดเรื่อง" });
  T(s, "นำเสนอผลงานปรับปรุงงาน  ·  ฝ่าย Utility", { x: MX, y: 1.5, w: 6.6, h: 0.4, fontSize: 14, bold: true, color: "93C5FD" });
  s.addText("E-Checksheet", { placeholder: "title" });
  s.addText("ระบบตรวจเช็คเครื่องจักรและพลังงานแบบดิจิทัล\nจากใบตรวจกระดาษ สู่ข้อมูลที่ใช้ตัดสินใจได้ทันที", { placeholder: "body" });
  [["ใบตรวจดิจิทัล", 1.75], ["แจ้งเตือนอัตโนมัติ", 1.95], ["พลังงาน", 1.15], ["แอปออฟไลน์", 1.5]].reduce((x, [t, w]) => {
    s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y: 5.05, w, h: 0.44, rectRadius: 0.22, fill: { color: "1E3A8A" }, line: { color: "93C5FD", width: 0.75 }, objectName: nm("pill") });
    T(s, t, { x, y: 5.05, w, h: 0.44, fontSize: 13, bold: true, color: C.background1, align: "center", valign: "middle" });
    return x + w + 0.15;
  }, MX);
  T(s, "AISIN  ·  2569", { x: MX, y: 6.6, w: 6, h: 0.35, fontSize: 12, color: "B8C4E0" });
  s.addImage({ path: IMG("dash.jpg"), x: 7.05, y: 1.45, w: 5.7, h: 3.5625, objectName: "ภาพหน้าจอ: ภาพรวมการตรวจเช็ค", altText: "ภาพหน้าจอระบบ: ภาพรวมการตรวจเช็คทุกโรงงาน" });
  phone(s, "phone_fill.jpg", 8.1, 3.3, 3.4, "หน้าจอมือถือ: ช่างกรอกใบตรวจ", 700 / 1453);
  s.addNotes("เรียนคณะกรรมการ วันนี้ขอนำเสนอผลงาน E-Checksheet ระบบตรวจเช็คเครื่องจักรและพลังงานแบบดิจิทัล ที่เปลี่ยนใบตรวจกระดาษให้เป็นข้อมูลที่หัวหน้างานและผู้บริหารใช้ตัดสินใจได้ทันที โดยจะเล่าตั้งแต่ที่มาของปัญหา วิธีหาสาเหตุ วิธีแก้ ผลที่ได้ และการนำไปใช้งานจริง");

  // ════════ 2 ลำดับการนำเสนอ ════════
  s = pres.addSlide({ masterName: "Content", sectionTitle: "เปิดเรื่อง" });
  head(s, "ลำดับการนำเสนอ", "เล่าเรื่องตามขั้นตอนการแก้ปัญหา 6 ขั้น");
  const agenda = [
    [I.factory_w, "ที่มาและความสำคัญ", "งานตรวจเช็คระบบสาธารณูปโภค ทำไมสำคัญ"],
    [I.alert_w, "ปัญหาที่พบ", "อะไรคือปัญหา และส่งผลกระทบอย่างไร"],
    [I.search_w, "การวิเคราะห์หาสาเหตุ", "หาสาเหตุอย่างเป็นระบบ จนถึงสาเหตุราก"],
    [I.target_w, "แนวทางและวิธีดำเนินการ", "เป้าหมาย การออกแบบระบบ และวิธีพัฒนา"],
    [I.check_w, "ผลลัพธ์ที่ได้", "เทียบก่อน–หลัง และประโยชน์ด้าน QCDSM"],
    [I.rocket_w, "การนำไปใช้และขยายผล", "ใครใช้อะไร อย่างไร และแผนขั้นต่อไป"],
  ];
  agenda.forEach(([ic, h1, d1], i) => {
    const w = 1.86, g = 0.188, x = MX + i * (w + g), y = 2.25;
    card(s, x, y, w, 3.55, { shadow: true, fill: C.background1, line: "D5DCEB" });
    bubble(s, x + (w - 0.85) / 2, y + 0.35, 0.85, ic, i === 4 ? C.accent3 : i === 1 ? C.accent2 : C.text2);
    T(s, String(i + 1).padStart(2, "0"), { x, y: y + 1.35, w, h: 0.4, fontSize: 14, bold: true, color: C.accent5, align: "center" });
    T(s, h1, { x: x + 0.15, y: y + 1.75, w: w - 0.3, h: 0.75, fontSize: 16, bold: true, color: C.text2, align: "center", valign: "middle" });
    T(s, d1, { x: x + 0.18, y: y + 2.55, w: w - 0.36, h: 0.9, fontSize: 12.5, color: C.accent5, align: "center" });
    if (i < 5) arrowR(s, x + w + 0.02, y + 0.78, g - 0.04, "9AA6C2");
  });
  takeaway(s, "ทุกขั้นตอบคำถามเดียว: ข้อมูลการตรวจ ไปถึงคนที่ต้องตัดสินใจได้เร็วแค่ไหน");
  s.addNotes("การนำเสนอแบ่งเป็น 6 ส่วนตามขั้นตอนการแก้ปัญหา เริ่มจากที่มา ปัญหา การหาสาเหตุ แนวทางแก้ไข ผลลัพธ์ และการนำไปใช้ ด้านบนขวาของทุกสไลด์มีแถบบอกว่าตอนนี้อยู่ขั้นไหน");

  // ════════ 3 ที่มา ════════
  pres.addSection({ title: "ที่มาและปัญหา" });
  s = pres.addSlide({ masterName: "Content", sectionTitle: "ที่มาและปัญหา" });
  head(s, "01  ·  ที่มาและความสำคัญ", "การตรวจเช็คประจำวัน คือด่านแรกที่ป้องกันเครื่องจักรหยุด");
  track(s, 0);
  T(s, "ระบบที่ต้องตรวจทุกกะ ทุกวัน ในหลายโรงงาน", { x: MX, y: 2.05, w: 5.8, h: 0.4, fontSize: 17, bold: true, color: C.text2 });
  const eq = [[I.wind, "เครื่องอัดอากาศ"], [I.snow, "ชิลเลอร์ / หอผึ่งเย็น"], [I.flame, "บอยเลอร์"], [I.drop, "บำบัดน้ำเสีย"], [I.zap, "ไฟฟ้า / มิเตอร์"], [I.gauge, "ปั๊ม / ระบบดับเพลิง"]];
  eq.forEach(([ic, t], i) => {
    const col = i % 2, row = Math.floor(i / 2), x = MX + col * 2.95, y = 2.6 + row * 1.0;
    card(s, x, y, 2.8, 0.82, { fill: C.background2 });
    bubble(s, x + 0.14, y + 0.11, 0.6, ic === I.zap ? I.zap_w : I[Object.keys(I).find((k) => I[k] === ic) + "_w"], C.text2);
    T(s, t, { x: x + 0.9, y, w: 1.85, h: 0.82, fontSize: 14.5, bold: true, color: C.text1, valign: "middle" });
  });
  T(s, "ผลการตรวจที่ถูกต้องและทันเวลา = รู้ความผิดปกติก่อนเครื่องเสีย ลดเวลาหยุดเครื่อง และเป็นหลักฐานตามมาตรฐาน ISO", { x: MX, y: 5.65, w: 5.8, h: 0.55, fontSize: 13, color: C.accent5 });
  // กระบวนการเดิม (As-is)
  card(s, 6.85, 2.05, 5.88, 4.05, { fill: C.background1, line: "D5DCEB", shadow: true });
  T(s, "กระบวนการเดิม (ใบตรวจกระดาษ)", { x: 7.15, y: 2.2, w: 5.3, h: 0.4, fontSize: 15, bold: true, color: C.accent2 });
  const asis = [["จดค่าในใบตรวจกระดาษ", "ช่าง · หน้างาน"], ["ส่งแฟ้มให้หัวหน้าตรวจ", "รอรวบรวมทั้งกะ / วัน"], ["คีย์ข้อมูลลง Excel", "ทำซ้ำอีกรอบ"], ["รวบรวมทำรายงาน", "สิ้นสัปดาห์ / สิ้นเดือน"], ["พบปัญหา → เขียนใบแจ้งซ่อม", "หลายวันหลังวันที่ตรวจ"]];
  asis.forEach(([a, b], i) => {
    const y = 2.72 + i * 0.66;
    num(s, 7.15, y, 0.44, i + 1, i === 4 ? C.accent2 : C.accent5, C.background1, 13);
    T(s, a, { x: 7.75, y: y - 0.04, w: 2.75, h: 0.52, fontSize: 14.5, bold: true, valign: "middle" });
    T(s, b, { x: 10.5, y: y - 0.04, w: 2.1, h: 0.52, fontSize: 12.5, color: C.accent5, valign: "middle" });
  });
  takeaway(s, "งานตรวจมีความสำคัญสูง แต่ข้อมูลเดินทางผ่านกระดาษ คน และการรอ กว่าจะถึงผู้ตัดสินใจ", C.text2);
  s.addNotes("งานตรวจเช็คประจำวันครอบคลุมระบบสาธารณูปโภคหลักของโรงงาน ทั้งเครื่องอัดอากาศ ชิลเลอร์ บอยเลอร์ บำบัดน้ำเสีย ระบบไฟฟ้า และปั๊ม ตรวจทุกกะทุกวันหลายโรงงาน ผลการตรวจที่ถูกต้องและทันเวลาช่วยให้รู้ความผิดปกติก่อนเครื่องเสีย แต่กระบวนการเดิมข้อมูลต้องผ่านกระดาษ แฟ้ม การคีย์ซ้ำ และการรวบรวม กว่าจะพบปัญหาก็ผ่านไปหลายวัน");

  // ════════ 4 ปัญหาที่พบ ════════
  s = pres.addSlide({ masterName: "Content", sectionTitle: "ที่มาและปัญหา" });
  head(s, "02  ·  ปัญหาที่พบ", "ข้อมูลมีอยู่แล้ว แต่ไปถึงคนตัดสินใจช้าเกินไป");
  track(s, 1);
  const pains = [
    [I.pen_o, "จดมือ แล้วคีย์ซ้ำ", "ลายมืออ่านยาก ตัวเลขคลาดเคลื่อน ช่างเสียเวลาทำเอกสาร"],
    [I.clock_o, "รู้ว่าขาดตรวจ เมื่อสายไปแล้ว", "ไม่มีใครเห็นว่ารอบไหนยังไม่ตรวจ จนถึงวันรวบรวมแฟ้ม"],
    [I.alert_o, "ค่าผิดปกติ ไม่มีใครเห็นทันที", "ค่าเกินเกณฑ์อยู่ในแฟ้ม หัวหน้ารู้เมื่อเครื่องมีปัญหาแล้ว"],
    [I.folder_o, "ค้นย้อนหลังและทำรายงานนาน", "ต้องเปิดแฟ้มทีละเดือน เพื่อดูแนวโน้มหรือหาหลักฐาน"],
  ];
  pains.forEach(([ic, h1, d1], i) => {
    const w = 2.86, g = 0.22, x = MX + i * (w + g), y = 2.1, h = 3.0;
    card(s, x, y, w, h, { fill: C.background1, line: "D5DCEB", shadow: true });
    bubble(s, x + 0.3, y + 0.3, 0.78, ic, "FDEBD8");
    T(s, String(i + 1).padStart(2, "0"), { x: x + w - 0.85, y: y + 0.38, w: 0.55, h: 0.4, fontSize: 14, bold: true, color: C.accent5, align: "right" });
    T(s, h1, { x: x + 0.3, y: y + 1.25, w: w - 0.55, h: 0.75, fontSize: 17, bold: true, color: C.text2 });
    T(s, d1, { x: x + 0.3, y: y + 2.0, w: w - 0.55, h: 0.9, fontSize: 13.5, color: C.accent5 });
  });
  T(s, "ผลกระทบ", { x: MX, y: 5.3, w: 1.4, h: 0.85, fontSize: 16, bold: true, color: C.accent2, valign: "middle" });
  [["เสี่ยงเครื่องหยุดกะทันหัน", I.wrench], ["พลังงานสูญเปล่า", I.zap], ["หลักฐาน Audit ไม่ครบ", I.shield], ["ภาระงานเอกสารสูง", I.clip]].forEach(([t, ic], i) => {
    const x = MX + 1.45 + i * 2.72;
    s.addImage({ data: ic, x, y: 5.52, w: 0.38, h: 0.38, objectName: nm("impact-icon") });
    T(s, t, { x: x + 0.48, y: 5.3, w: 2.2, h: 0.85, fontSize: 13.5, bold: true, color: C.text1, valign: "middle" });
  });
  takeaway(s, "โจทย์: ทำให้ผลตรวจไปถึงคนที่ต้องรู้ ภายในไม่กี่นาที ไม่ใช่หลายวัน", C.accent2);
  s.addNotes("ปัญหาหลักไม่ใช่การไม่มีข้อมูล ช่างตรวจทุกวันอยู่แล้ว แต่ข้อมูลอยู่บนกระดาษ ต้องคีย์ซ้ำ ไม่มีใครเห็นว่ารอบไหนขาดตรวจจนสายไป ค่าผิดปกติอยู่ในแฟ้มโดยไม่มีใครเห็นทันที และการค้นย้อนหลังใช้เวลานาน ผลกระทบคือความเสี่ยงเครื่องหยุด พลังงานที่สูญเปล่าโดยไม่รู้ตัว หลักฐานการตรวจไม่ครบเมื่อมีการตรวจประเมิน และภาระงานเอกสาร โจทย์จึงคือทำให้ผลตรวจไปถึงคนที่ต้องรู้ภายในไม่กี่นาที");

  // ════════ 5 วิธีหาสาเหตุ ════════
  pres.addSection({ title: "การวิเคราะห์หาสาเหตุ" });
  s = pres.addSlide({ masterName: "Content", sectionTitle: "การวิเคราะห์หาสาเหตุ" });
  head(s, "03  ·  วิธีการหาสาเหตุ", "หาสาเหตุอย่างเป็นระบบ 4 ขั้น ก่อนลงมือแก้");
  track(s, 2);
  const meth = [
    [I.eye_w, "เดินดูหน้างาน (Gemba)", "ติดตามใบตรวจ 1 ใบ ตั้งแต่จดที่เครื่อง จนถึงอยู่ในรายงาน"],
    [I.route_w, "ทำแผนผังกระบวนการเดิม", "เขียนขั้นตอนจริงทุกขั้น ระบุจุดที่ต้องรอ และจุดที่ทำซ้ำ"],
    [I.msg_w, "รับฟังผู้ใช้ 3 กลุ่ม", "ช่างตรวจ · หัวหน้างาน · ผู้จัดการ — แต่ละกลุ่มติดตรงไหน"],
    [I.fish_w, "ผังก้างปลา + ทำไม-ทำไม", "จัดกลุ่มสาเหตุ แล้วถาม “ทำไม” ต่อจนถึงสาเหตุราก"],
  ];
  meth.forEach(([ic, h1, d1], i) => {
    const w = 2.75, g = 0.37, x = MX + i * (w + g), y = 2.15;
    card(s, x, y, w, 3.6, { fill: C.background2 });
    num(s, x + 0.25, y + 0.25, 0.5, i + 1, C.accent1, C.background1, 15);
    bubble(s, x + (w - 1.0) / 2, y + 0.75, 1.0, ic, C.text2);
    T(s, h1, { x: x + 0.2, y: y + 1.95, w: w - 0.4, h: 0.55, fontSize: 16, bold: true, color: C.text2, align: "center", valign: "middle" });
    T(s, d1, { x: x + 0.25, y: y + 2.55, w: w - 0.5, h: 0.95, fontSize: 13, color: C.accent5, align: "center" });
    if (i < 3) arrowR(s, x + w + 0.04, y + 1.25, g - 0.08, C.accent1);
  });
  takeaway(s, "ผลการวิเคราะห์: สาเหตุไม่ได้อยู่ที่คน แต่อยู่ที่ “เส้นทางของข้อมูล” ที่ช้าและขาดตอน");
  s.addNotes("ก่อนลงมือแก้ เราหาสาเหตุอย่างเป็นระบบ 4 ขั้น เริ่มจากเดินดูหน้างานติดตามใบตรวจหนึ่งใบตั้งแต่จดจนเข้ารายงาน ทำแผนผังกระบวนการเดิมเพื่อหาจุดที่ต้องรอและจุดที่ทำซ้ำ รับฟังผู้ใช้ทั้งช่าง หัวหน้างาน และผู้จัดการ แล้วนำมาวิเคราะห์ด้วยผังก้างปลาและการถามทำไมต่อเนื่อง ข้อสรุปคือปัญหาไม่ได้อยู่ที่คน แต่อยู่ที่เส้นทางของข้อมูล");

  // ════════ 6 ผังก้างปลา ════════
  s = pres.addSlide({ masterName: "Content", sectionTitle: "การวิเคราะห์หาสาเหตุ" });
  head(s, "03  ·  ผังก้างปลา (Fishbone)", "สาเหตุที่ทำให้ผลตรวจถึงผู้ตัดสินใจช้า");
  track(s, 2);
  const spineY = 4.18, sx = MX + 0.1, ex = 9.9;
  s.addShape(pres.shapes.LINE, { x: sx, y: spineY, w: ex - sx, h: 0, line: { color: C.text2, width: 3, endArrowType: "triangle" }, objectName: nm("spine") });
  card(s, ex + 0.08, spineY - 0.85, 2.8, 1.7, { fill: C.accent2 });
  T(s, "ผลตรวจถึงผู้ตัดสินใจช้า\n(เป็นวัน)", { x: ex + 0.2, y: spineY - 0.85, w: 2.56, h: 1.7, fontSize: 17, bold: true, color: C.background1, align: "center", valign: "middle" });
  const bones = [
    ["คน", ["จดด้วยมือ ลายมืออ่านยาก", "ต้องจำเกณฑ์ของแต่ละหัวข้อเอง"]],
    ["วิธีการ", ["ส่งต่อด้วยแฟ้ม / กระดาษ", "คีย์ข้อมูลซ้ำลง Excel"]],
    ["เครื่องมือ / ระบบ", ["SCADA · CMMS · มิเตอร์ แยกกัน", "ไม่มีระบบแจ้งเตือนอัตโนมัติ"]],
    ["การวัด / ติดตาม", ["ไม่เห็นสถานะรอบตรวจแบบทันที", "ไม่มีการวิเคราะห์แนวโน้ม"]],
    ["ข้อมูล", ["ใบตรวจหลายแบบ ไม่เป็นมาตรฐาน", "ค้นข้อมูลย้อนหลังยาก"]],
    ["สภาพแวดล้อม", ["จุดตรวจอับสัญญาณ Wi-Fi", "ไม่มีอินเทอร์เน็ตในพื้นที่ผลิต"]],
  ];
  bones.forEach(([cat, items], i) => {
    const top = i < 3, col = i % 3, bx = sx + 0.45 + col * 2.95;
    const y1 = top ? 2.15 : spineY + 0.25, y2 = top ? spineY - 0.25 : 6.1;
    // ก้างเฉียงเข้าหากระดูกสันหลัง
    s.addShape(pres.shapes.LINE, { x: bx + 0.35, y: top ? 2.55 : spineY, w: 0.75, h: top ? spineY - 2.55 : 6.0 - spineY - 0.35, flipV: !top, line: { color: C.accent5, width: 1.5 }, objectName: nm("bone") });
    card(s, bx - 0.05, top ? 1.98 : 5.72, 1.6, 0.42, { fill: C.text2 });
    T(s, cat, { x: bx - 0.05, y: top ? 1.98 : 5.72, w: 1.6, h: 0.42, fontSize: 13, bold: true, color: C.background1, align: "center", valign: "middle" });
    T(s, items.map((t, k) => ({ text: t, options: { bullet: true, breakLine: k < items.length - 1 } })), {
      x: bx + 0.95, y: top ? 2.55 : spineY + 0.25, w: 1.95, h: top ? 1.35 : 1.35, fontSize: 12, color: C.text1, paraSpaceAfter: 4, valign: top ? "top" : "top" });
    void y1; void y2;
  });
  s.addNotes("เมื่อจัดกลุ่มสาเหตุด้วยผังก้างปลา 6 ด้าน พบว่า ด้านคนคือการจดด้วยมือและต้องจำเกณฑ์เอง ด้านวิธีการคือการส่งต่อด้วยแฟ้มและคีย์ซ้ำ ด้านระบบคือ SCADA CMMS และมิเตอร์พลังงานแยกกัน ไม่มีการแจ้งเตือนอัตโนมัติ ด้านการติดตามคือไม่เห็นสถานะรอบตรวจทันที ด้านข้อมูลคือใบตรวจไม่เป็นมาตรฐานและค้นยาก และด้านสภาพแวดล้อมคือจุดตรวจอับสัญญาณและไม่มีอินเทอร์เน็ตในพื้นที่ผลิต");

  // ════════ 7 ทำไม-ทำไม → สาเหตุราก ════════
  s = pres.addSlide({ masterName: "Content", sectionTitle: "การวิเคราะห์หาสาเหตุ" });
  head(s, "03  ·  วิเคราะห์ทำไม-ทำไม (5 Why)", "จากอาการ สู่สาเหตุราก 4 ข้อ");
  track(s, 2);
  const why = [
    ["ทำไมพบความผิดปกติช้า?", "ค่าเกินเกณฑ์อยู่ในใบตรวจ ไม่มีใครเห็นทันที"],
    ["ทำไมไม่มีใครเห็นทันที?", "ใบตรวจอยู่ในแฟ้ม รอรวบรวมทั้งกะ / ทั้งวัน"],
    ["ทำไมต้องรอรวบรวม?", "ข้อมูลอยู่บนกระดาษ ต้องคนส่งต่อและคีย์ซ้ำ"],
    ["ทำไมยังใช้กระดาษ?", "ไม่มีเครื่องมือบันทึก ณ จุดตรวจ ที่ใช้ได้แม้ไม่มีสัญญาณ"],
    ["ทำไมระบบเดิมช่วยไม่ได้?", "SCADA · CMMS · พลังงาน แยกกัน ไม่มีระบบกลางเชื่อมข้อมูล"],
  ];
  why.forEach(([q, a], i) => {
    const y = 2.05 + i * 0.82;
    num(s, MX, y + 0.08, 0.5, i + 1, C.accent1, C.background1, 14);
    T(s, q, { x: MX + 0.65, y, w: 2.85, h: 0.66, fontSize: 14, bold: true, color: C.text2, valign: "middle" });
    card(s, MX + 3.55, y, 3.3, 0.66, { fill: C.background2 });
    T(s, a, { x: MX + 3.7, y, w: 3.05, h: 0.66, fontSize: 12.5, color: C.text1, valign: "middle" });
  });
  card(s, 7.75, 2.05, 4.98, 4.05, { fill: C.text2 });
  T(s, "สาเหตุราก (Root Cause)", { x: 8.05, y: 2.2, w: 4.4, h: 0.45, fontSize: 17, bold: true, color: "93C5FD" });
  [["R1", "ข้อมูลเกิดบนกระดาษ ต้องแปลงซ้ำหลายรอบ"], ["R2", "ไม่มีการเทียบเกณฑ์และแจ้งเตือนอัตโนมัติ"], ["R3", "ระบบ SCADA · CMMS · พลังงาน แยกส่วนกัน"], ["R4", "หน้างานไม่มีสัญญาณ จึงใช้ระบบออนไลน์ไม่ได้"]].forEach(([r, t], i) => {
    const y = 2.8 + i * 0.8;
    num(s, 8.05, y, 0.55, r, C.accent2, C.background1, 13);
    T(s, t, { x: 8.75, y: y - 0.08, w: 3.8, h: 0.7, fontSize: 14.5, bold: true, color: C.background1, valign: "middle" });
  });
  s.addNotes("เมื่อถามทำไมต่อเนื่อง จากอาการว่าพบความผิดปกติช้า ไล่ไปจนพบว่าข้อมูลอยู่บนกระดาษต้องส่งต่อและคีย์ซ้ำ ไม่มีเครื่องมือบันทึกที่จุดตรวจที่ใช้ได้แม้ไม่มีสัญญาณ และระบบเดิมแยกส่วนกัน สรุปเป็นสาเหตุราก 4 ข้อ R1 ถึง R4 ซึ่งแต่ละข้อจะมีมาตรการแก้ไขโดยตรง");

  // ════════ 8 เป้าหมาย ════════
  pres.addSection({ title: "แนวทางและวิธีดำเนินการ" });
  s = pres.addSlide({ masterName: "Content", sectionTitle: "แนวทางและวิธีดำเนินการ" });
  head(s, "04  ·  เป้าหมาย", "ลดเวลาทุกขั้น จากหลักวัน เหลือหลักนาที");
  track(s, 3);
  const goals = [
    [I.pen, "บันทึกครั้งเดียว", "ไม่คีย์ซ้ำ ค่าที่ SCADA มีอยู่แล้วลงให้เอง"],
    [I.bell, "รู้ความผิดปกติทันที", "เทียบเกณฑ์ทันทีที่ส่ง แจ้งผู้รับผิดชอบเป็นลำดับขั้น"],
    [I.eye, "เห็นสถานะทุกรอบตรวจ", "รอตรวจ · เลยกำหนด · ขาดตรวจ แบบทันที ทุกโรงงาน"],
    [I.file, "รายงานพร้อมใช้", "รายงานและหลักฐานการตรวจ ออก PDF / Excel ได้ทันที"],
    [I.wifi, "ใช้ได้ทุกจุด", "ทำงานได้แม้ไม่มีสัญญาณ ส่งข้อมูลเองเมื่อกลับมาต่อ Wi-Fi"],
    [I.zap, "เห็นพลังงานเป็นบาท", "การใช้ไฟรายหน่วยงาน ค่าไฟ และการใช้ไฟช่วงไม่ผลิต"],
  ];
  goals.forEach(([ic, h1, d1], i) => {
    const col = i % 3, row = Math.floor(i / 3), w = 3.9, x = MX + col * (w + 0.2), y = 2.1 + row * 1.95;
    card(s, x, y, w, 1.75, { fill: C.background1, line: "D5DCEB", shadow: true });
    bubble(s, x + 0.25, y + 0.3, 0.75, ic === I.wifi ? I.wifi_w : I[Object.keys(I).find((k) => I[k] === ic) + "_w"], C.text2);
    T(s, h1, { x: x + 1.2, y: y + 0.25, w: w - 1.4, h: 0.5, fontSize: 17, bold: true, color: C.text2, valign: "middle" });
    T(s, d1, { x: x + 1.2, y: y + 0.78, w: w - 1.4, h: 0.85, fontSize: 13.5, color: C.accent5 });
  });
  s.addNotes("จากสาเหตุราก เราตั้งเป้าหมายหลักคือลดเวลาทุกขั้นจากหลักวันเหลือหลักนาที แยกเป็น 6 เป้าหมายย่อย บันทึกครั้งเดียว รู้ความผิดปกติทันที เห็นสถานะทุกรอบตรวจ รายงานพร้อมใช้ ใช้ได้ทุกจุดแม้ไม่มีสัญญาณ และเห็นการใช้พลังงานเป็นตัวเงิน");

  // ════════ 9 สาเหตุ → มาตรการ ════════
  s = pres.addSlide({ masterName: "Content", sectionTitle: "แนวทางและวิธีดำเนินการ" });
  head(s, "04  ·  แนวทางแก้ไข", "ทุกสาเหตุราก มีมาตรการแก้ตรงจุด");
  track(s, 3);
  const fixes = [
    ["R1", "ข้อมูลเกิดบนกระดาษ", I.qr_w, "บันทึกดิจิทัล ณ จุดตรวจ", "สแกน QR ที่เครื่อง เปิดใบตรวจถูกเครื่อง กรอกบนมือถือ ถ่ายรูป ลงชื่อ"],
    ["R2", "ไม่มีการเตือนอัตโนมัติ", I.bell_w, "เทียบเกณฑ์และแจ้งเตือนอัตโนมัติ", "ค่าเกินเกณฑ์แจ้งหัวหน้าทันที ไม่มีคนรับ → ส่งต่อขั้นถัดไป · NG เปิดใบแจ้งซ่อมเอง"],
    ["R3", "ระบบแยกส่วนกัน", I.link_w, "ระบบกลางเชื่อมทุกแหล่ง", "ดึงค่าจาก SCADA · เปิดงานใน UT-CMMS · รวมข้อมูลมิเตอร์พลังงาน ล็อกอินเดียว"],
    ["R4", "หน้างานไม่มีสัญญาณ", I.phone_w, "แอปมือถือที่ทำงานออฟไลน์", "แอป E-Check เก็บงานและแบบฟอร์มในเครื่อง ส่งผลตรวจเองเมื่อมีสัญญาณ แม้ปิดแอป"],
  ];
  T(s, "สาเหตุราก", { x: MX, y: 1.98, w: 3.2, h: 0.35, fontSize: 13, bold: true, color: C.accent5 });
  T(s, "มาตรการแก้ไข", { x: MX + 4.15, y: 1.98, w: 7.9, h: 0.35, fontSize: 13, bold: true, color: C.accent5 });
  fixes.forEach(([r, c, ic, h1, d1], i) => {
    const y = 2.38 + i * 0.95;
    card(s, MX, y, 3.3, 0.8, { fill: "FDEBD8" });
    num(s, MX + 0.15, y + 0.15, 0.5, r, C.accent2, C.background1, 12);
    T(s, c, { x: MX + 0.8, y, w: 2.45, h: 0.8, fontSize: 14.5, bold: true, color: C.text1, valign: "middle" });
    arrowR(s, MX + 3.38, y + 0.4, 0.65, C.accent1);
    card(s, MX + 4.15, y, CW - 4.15, 0.8, { fill: C.background2 });
    bubble(s, MX + 4.3, y + 0.1, 0.6, ic, C.accent1);
    T(s, h1, { x: MX + 5.1, y, w: 3.3, h: 0.8, fontSize: 15, bold: true, color: C.text2, valign: "middle" });
    T(s, d1, { x: MX + 8.45, y, w: CW - 8.6, h: 0.8, fontSize: 12.5, color: C.text1, valign: "middle" });
  });
  takeaway(s, "แนวคิดหลัก: หนึ่งระบบ ปิดวงจรการตรวจเช็คตั้งแต่จุดตรวจ จนถึงการแจ้งซ่อมและรายงาน");
  s.addNotes("แต่ละสาเหตุรากมีมาตรการแก้ตรงจุด R1 ข้อมูลเกิดบนกระดาษ แก้ด้วยการบันทึกดิจิทัลที่จุดตรวจผ่านการสแกน QR R2 ไม่มีการเตือน แก้ด้วยการเทียบเกณฑ์และแจ้งเตือนอัตโนมัติเป็นลำดับขั้น พร้อมเปิดใบแจ้งซ่อมเอง R3 ระบบแยกกัน แก้ด้วยระบบกลางที่เชื่อม SCADA UT-CMMS และมิเตอร์พลังงาน และ R4 หน้างานไม่มีสัญญาณ แก้ด้วยแอปมือถือที่ทำงานออฟไลน์");

  // ════════ 10 ภาพรวมระบบ ════════
  s = pres.addSlide({ masterName: "Content", sectionTitle: "แนวทางและวิธีดำเนินการ" });
  head(s, "04  ·  การออกแบบระบบ", "ภาพรวมระบบ: ข้อมูลไหลจากจุดตรวจ ถึงผู้ตัดสินใจโดยอัตโนมัติ");
  track(s, 3);
  // ซ้าย: หน้างาน
  card(s, MX, 2.1, 3.1, 3.95, { fill: C.background2 });
  T(s, "หน้างาน", { x: MX + 0.25, y: 2.22, w: 2.6, h: 0.4, fontSize: 15, bold: true, color: C.accent5 });
  [[I.phone_w, "แอป E-Check", "Android · ใช้ได้แม้ไม่มีสัญญาณ"], [I.qr_w, "สแกน QR ที่เครื่องจักร", "เปิดใบตรวจถูกเครื่อง"], [I.monitor_w, "เว็บบนคอม / แท็บเล็ต", "ไม่ต้องติดตั้งโปรแกรม"]].forEach(([ic, a, b], i) => {
    const y = 2.75 + i * 1.08;
    bubble(s, MX + 0.22, y, 0.66, ic, C.accent1);
    T(s, a, { x: MX + 1.02, y: y - 0.04, w: 2.0, h: 0.42, fontSize: 13.5, bold: true, color: C.text2 });
    T(s, b, { x: MX + 1.02, y: y + 0.36, w: 2.0, h: 0.35, fontSize: 12, color: C.accent5 });
  });
  arrowR(s, MX + 3.18, 4.07, 0.62, C.accent1);
  // กลาง: เซิร์ฟเวอร์
  card(s, 4.48, 2.1, 4.35, 3.95, { fill: C.text2 });
  bubble(s, 4.48 + (4.35 - 0.8) / 2, 2.3, 0.8, I.server_w, C.accent1);
  T(s, "E-Checksheet Server", { x: 4.6, y: 3.15, w: 4.1, h: 0.45, fontSize: 18, bold: true, color: C.background1, align: "center" });
  T(s, "เครื่องเดียวในโรงงาน · ทำงานในเครือข่ายภายใน", { x: 4.6, y: 3.58, w: 4.1, h: 0.35, fontSize: 12, color: "B8C4E0", align: "center" });
  ["ใบตรวจ · รอบตรวจ · เกณฑ์", "แจ้งเตือน L1 → L2 → L3", "อนุมัติ · ลงนาม · รายงาน", "พลังงาน · ค่าไฟ · เป้าหมาย"].forEach((t, i) => {
    const x = 4.75 + (i % 2) * 2.0, y = 4.1 + Math.floor(i / 2) * 0.86;
    card(s, x, y, 1.85, 0.7, { fill: "1E3A8A", line: "3B5BB5" });
    T(s, t, { x: x + 0.08, y, w: 1.69, h: 0.7, fontSize: 11.5, bold: true, color: C.background1, align: "center", valign: "middle" });
  });
  arrowR(s, 8.9, 4.07, 0.62, C.accent1);
  // ขวา: ระบบที่เชื่อม + ผู้ใช้
  card(s, 9.6, 2.1, 3.13, 3.95, { fill: C.background2 });
  T(s, "เชื่อมต่อ / ส่งต่อ", { x: 9.85, y: 2.22, w: 2.7, h: 0.4, fontSize: 15, bold: true, color: C.accent5 });
  [[I.db_w, "SCADA / Historian", "ดึงค่าลงใบตรวจเอง"], [I.wrench_w, "UT-CMMS", "เปิดใบแจ้งซ่อมอัตโนมัติ"], [I.zap_w, "มิเตอร์พลังงาน", "ไฟฟ้า · ลม · น้ำ"], [I.bell_w, "LINE · Teams · อีเมล", "แจ้งเตือนผู้รับผิดชอบ"]].forEach(([ic, a, b], i) => {
    const y = 2.7 + i * 0.83;
    bubble(s, 9.8, y, 0.55, ic, C.accent6);
    T(s, a, { x: 10.48, y: y - 0.06, w: 2.2, h: 0.36, fontSize: 13, bold: true, color: C.text2 });
    T(s, b, { x: 10.48, y: y + 0.27, w: 2.2, h: 0.3, fontSize: 11.5, color: C.accent5 });
  });
  takeaway(s, "ผู้ใช้ทุกระดับดูข้อมูลชุดเดียวกัน: ช่าง (มือถือ) · หัวหน้างาน (แดชบอร์ด) · ผู้บริหาร (ภาพรวม / จอห้องควบคุม)");
  s.addNotes("ภาพรวมระบบมี 3 ส่วน ด้านซ้ายคือหน้างาน ช่างใช้แอป E-Check บนมือถือหรือเว็บบนแท็บเล็ต สแกน QR ที่เครื่องจักร ตรงกลางคือ E-Checksheet Server ติดตั้งเครื่องเดียวในเครือข่ายภายในโรงงาน ทำหน้าที่จัดการใบตรวจ รอบตรวจ เกณฑ์ แจ้งเตือน รายงาน และพลังงาน ด้านขวาคือการเชื่อมต่อกับ SCADA UT-CMMS มิเตอร์พลังงาน และช่องทางแจ้งเตือน ผู้ใช้ทุกระดับดูข้อมูลชุดเดียวกัน");

  // ════════ 11 วิธีดำเนินการ ════════
  s = pres.addSlide({ masterName: "Content", sectionTitle: "แนวทางและวิธีดำเนินการ" });
  head(s, "04  ·  วิธีดำเนินการ", "พัฒนาเป็นรอบสั้น ทดสอบทุกครั้ง ก่อนส่งให้หน้างานใช้");
  track(s, 3);
  const cyc = [[I.msg_w, "รับโจทย์จากหน้างาน"], [I.cpu_w, "ออกแบบ / พัฒนา"], [I.flask_w, "ทดสอบอัตโนมัติ"], [I.rocket_w, "ส่งเวอร์ชันใหม่"], [I.rotate_w, "เก็บผลตอบรับ"]];
  cyc.forEach(([ic, t], i) => {
    const x = MX + i * 1.3, y = 2.2;
    bubble(s, x + 0.17, y, 0.8, ic, i === 2 ? C.accent3 : C.text2);
    T(s, t, { x: x - 0.05, y: y + 0.88, w: 1.25, h: 0.6, fontSize: 12, bold: true, color: C.text2, align: "center" });
    if (i < 4) arrowR(s, x + 1.0, y + 0.4, 0.42, "9AA6C2");
  });
  card(s, MX, 3.95, 6.3, 2.1, { fill: C.background2 });
  T(s, "มาตรฐานคุณภาพก่อนส่งทุกเวอร์ชัน", { x: MX + 0.25, y: 4.05, w: 5.8, h: 0.4, fontSize: 15, bold: true, color: C.text2 });
  T(s, [
    { text: "ชุดทดสอบอัตโนมัติ 799 ข้อ ต้องผ่านทั้งหมด", options: { bullet: true, breakLine: true } },
    { text: "ทดสอบหน้าจอจริงในเบราว์เซอร์ ทั้งจอคอมและจอมือถือ", options: { bullet: true, breakLine: true } },
    { text: "ทดสอบบน Windows อัตโนมัติ และสร้างแอป Android ที่เซ็นรับรองแล้ว", options: { bullet: true, breakLine: true } },
    { text: "ทุกเวอร์ชันมีบันทึกการเปลี่ยนแปลง และติดตั้งทับได้โดยข้อมูลไม่หาย", options: { bullet: true } },
  ], { x: MX + 0.25, y: 4.5, w: 5.85, h: 1.5, fontSize: 13, color: C.text1, paraSpaceAfter: 5 });
  // ระยะการพัฒนา
  T(s, "ระยะการพัฒนา", { x: 7.3, y: 2.05, w: 5.4, h: 0.4, fontSize: 15, bold: true, color: C.text2 });
  const phases = [
    ["ใบตรวจดิจิทัล + รอบตรวจ", "สแกน QR · กรอกบนมือถือ · สถานะรอบตรวจ"],
    ["แจ้งเตือน + เชื่อมระบบ", "แจ้งเตือน L1–L3 · UT-CMMS · ดึงค่า SCADA"],
    ["วิเคราะห์ + รายงาน", "แดชบอร์ด · กราฟควบคุม · รายงาน PDF / Excel"],
    ["บริหารพลังงาน", "ภาพรวมพลังงาน · รายหน่วยงาน · ค่าไฟ · เป้าหมาย"],
    ["แอปมือถือออฟไลน์", "แอป E-Check · ใช้ได้แม้ไม่มีสัญญาณ · ส่งเอง"],
  ];
  s.addShape(pres.shapes.LINE, { x: 7.52, y: 2.68, w: 0, h: 3.3, line: { color: "C7D0E3", width: 2 }, objectName: nm("timeline") });
  phases.forEach(([a, b], i) => {
    const y = 2.55 + i * 0.7;
    num(s, 7.3, y, 0.44, i + 1, i === 4 ? C.accent3 : C.accent1, C.background1, 13);
    T(s, a, { x: 7.92, y: y - 0.06, w: 4.8, h: 0.32, fontSize: 14, bold: true, color: C.text2 });
    T(s, b, { x: 7.92, y: y + 0.26, w: 4.8, h: 0.3, fontSize: 12, color: C.accent5 });
  });
  takeaway(s, "ส่งมอบทีละส่วนให้หน้างานใช้ได้จริงตั้งแต่ระยะแรก แล้วปรับตามเสียงผู้ใช้");
  s.addNotes("วิธีดำเนินการคือพัฒนาเป็นรอบสั้น รับโจทย์จากหน้างาน พัฒนา ทดสอบอัตโนมัติ ส่งเวอร์ชันใหม่ และเก็บผลตอบรับ ทุกเวอร์ชันต้องผ่านชุดทดสอบอัตโนมัติ 799 ข้อ ทดสอบหน้าจอจริงทั้งจอคอมและมือถือ ทดสอบบน Windows และสร้างแอป Android ที่เซ็นรับรองแล้ว การพัฒนาแบ่ง 5 ระยะ ตั้งแต่ใบตรวจดิจิทัล การแจ้งเตือนและเชื่อมระบบ การวิเคราะห์และรายงาน การบริหารพลังงาน จนถึงแอปมือถือที่ใช้ได้แม้ไม่มีสัญญาณ");

  // ════════ 12 ผลงาน: หน้างาน ════════
  pres.addSection({ title: "ผลลัพธ์" });
  s = pres.addSlide({ masterName: "Content", sectionTitle: "ผลลัพธ์" });
  head(s, "05  ·  ผลงาน: หน้างาน (ช่างตรวจ)", "ช่างตรวจบนมือถือ ระบบช่วยตรวจเกณฑ์ทุกค่า");
  track(s, 4);
  const pr = 700 / 1453;
  phone(s, "phone_scan.jpg", MX + 0.08, 2.1, 3.85, "หน้าจอมือถือ: สแกน QR ที่เครื่อง", pr);
  phone(s, "phone_fill.jpg", MX + 2.18, 2.1, 3.85, "หน้าจอมือถือ: กรอกใบตรวจพร้อมเกณฑ์", pr);
  phone(s, "app_scan.jpg", MX + 4.28, 2.1, 3.85, "แอป E-Check: สแกน QR ด้วยกล้องสด", 390 / 812);
  const fw = [
    [I.qr_w, "สแกน QR เปิดใบตรวจถูกเครื่อง", "ไม่ต้องค้นหา ไม่ผิดเครื่อง ไม่ผิดแบบฟอร์ม"],
    [I.check_w, "บอกเกณฑ์ทันทีขณะกรอก", "ค่าเกินเกณฑ์เตือนก่อนส่ง พร้อมค่าครั้งก่อนให้เทียบ"],
    [I.clip_w, "ถ่ายรูป · ลงชื่อ · ระบุเหตุผล", "หลักฐานการตรวจครบในที่เดียว"],
    [I.cloudoff_w, "ทำงานได้แม้ไม่มีสัญญาณ", "เก็บในเครื่อง ส่งเองเมื่อกลับมาต่อ Wi-Fi แม้ปิดแอป"],
  ];
  fw.forEach(([ic, h1, d1], i) => {
    const x = 7.0, y = 2.15 + i * 0.98;
    bubble(s, x, y, 0.66, ic, C.text2);
    T(s, h1, { x: x + 0.85, y: y - 0.04, w: 4.85, h: 0.4, fontSize: 16, bold: true, color: C.text2 });
    T(s, d1, { x: x + 0.85, y: y + 0.37, w: 4.85, h: 0.4, fontSize: 13, color: C.accent5 });
  });
  takeaway(s, "กรอกครั้งเดียว ข้อมูลถึงระบบทันที — ไม่มีการคีย์ซ้ำลง Excel", C.accent3);
  s.addNotes("ผลงานส่วนแรกคือหน้างาน ช่างสแกน QR ที่เครื่องจักร ระบบเปิดใบตรวจที่ถูกต้องให้ทันที ขณะกรอกระบบบอกเกณฑ์และค่าครั้งก่อน ถ้าเกินเกณฑ์จะเตือนก่อนส่ง ถ่ายรูปและลงชื่อได้ในที่เดียว และทำงานได้แม้ไม่มีสัญญาณ เมื่อกลับมาต่อ Wi-Fi แอปส่งผลตรวจเองแม้ปิดแอปไปแล้ว");

  // ════════ 13 ผลงาน: หัวหน้า / ผู้บริหาร ════════
  s = pres.addSlide({ masterName: "Content", sectionTitle: "ผลลัพธ์" });
  head(s, "05  ·  ผลงาน: หัวหน้างานและผู้บริหาร", "เห็นทุกโรงงานในหน้าเดียว และรู้ปัญหาทันทีที่เกิด");
  track(s, 4);
  shot(s, "dash.jpg", MX + 0.06, 2.1, 6.4, 4.0, "ภาพหน้าจอ: แดชบอร์ดภาพรวมการตรวจเช็ค");
  T(s, "แจ้งเตือนเป็นลำดับขั้น เมื่อไม่มีผู้รับทราบตามเวลา", { x: 7.4, y: 2.05, w: 5.3, h: 0.4, fontSize: 15, bold: true, color: C.text2 });
  [["L1", "ทันที", "หัวหน้างานของพื้นที่"], ["L2", "30 นาที", "ผู้ดูแลระบบ"], ["L3", "120 นาที", "ผู้จัดการ (เฉพาะวิกฤต)"]].forEach(([l, t, who], i) => {
    const y = 2.6 + i * 0.72;
    card(s, 7.4, y, 5.33, 0.6, { fill: i === 0 ? "FDEBD8" : C.background2 });
    num(s, 7.5, y + 0.07, 0.46, l, i === 2 ? C.accent4 : C.accent2, C.background1, 12);
    T(s, t, { x: 8.1, y, w: 1.3, h: 0.6, fontSize: 14, bold: true, color: C.text2, valign: "middle" });
    T(s, who, { x: 9.4, y, w: 3.2, h: 0.6, fontSize: 13.5, color: C.text1, valign: "middle" });
  });
  [[I.wrench_w, "ผล NG → เปิดใบแจ้งซ่อม UT-CMMS ให้อัตโนมัติ"], [I.eye_w, "สถานะรอบตรวจ: รอตรวจ · เลยกำหนด · ขาดตรวจ"], [I.tv_w, "โหมดจอห้องควบคุม รีเฟรชเองทุกนาที"]].forEach(([ic, t], i) => {
    const y = 4.88 + i * 0.47;
    bubble(s, 7.4, y, 0.38, ic, C.accent1);
    T(s, t, { x: 7.92, y, w: 4.8, h: 0.38, fontSize: 13, color: C.text1, valign: "middle" });
  });
  takeaway(s, "จาก “รู้เมื่อเปิดแฟ้ม” เป็น “รู้ทันทีที่ช่างกดส่ง” พร้อมใบแจ้งซ่อมที่เปิดให้แล้ว", C.accent3);
  s.addNotes("ส่วนที่สองคือหัวหน้างานและผู้บริหาร เห็นสถานะทุกโรงงานในหน้าเดียว เจาะลงถึงพื้นที่และเครื่องได้ เมื่อพบค่าผิดปกติ ระบบแจ้งหัวหน้างานทันที ถ้าไม่มีใครรับทราบภายใน 30 นาทีส่งต่อผู้ดูแลระบบ และ 120 นาทีส่งต่อผู้จัดการสำหรับกรณีวิกฤต ผลที่เป็น NG เปิดใบแจ้งซ่อมใน UT-CMMS ให้อัตโนมัติ และมีโหมดจอห้องควบคุม");

  // ════════ 14 ผลงาน: พลังงาน ════════
  s = pres.addSlide({ masterName: "Content", sectionTitle: "ผลลัพธ์" });
  head(s, "05  ·  ผลงาน: บริหารพลังงาน", "เห็นการใช้ไฟรายหน่วยงาน เป็นตัวเงิน ทุก 15 นาที");
  track(s, 4);
  shot(s, "energy_ov.jpg", MX + 0.06, 2.1, 5.0, 4.0, "ภาพหน้าจอ: ภาพรวมพลังงานรายหน่วยงาน");
  phone(s, "app_sum_energy.jpg", 5.95, 2.15, 3.9, "แอป E-Check: ภาพรวมพลังงานล่าสุด ดูได้แม้ไม่มีสัญญาณ", 700 / 1458);
  [[I.gauge_w, "ใช้ไฟวันนี้ · kW ตอนนี้ · ค่าไฟ", "เทียบเมื่อวานช่วงเวลาเดียวกัน พร้อมสรุปเป็นข้อความ"], [I.users_w, "หน่วยงานของฉัน · เป้าหมาย", "เป้ารายเดือน · ใช้ไปแล้วกี่ % · จัดอันดับหน่วยงาน"], [I.coins_w, "ใช้ไฟช่วงไม่ผลิต เป็นบาท", "เห็นการสูญเปล่านอกเวลาทำงาน เพื่อลดได้ตรงจุด"], [I.phone_w, "ดูบนมือถือได้แม้ออฟไลน์", "แอปเก็บภาพรวมล่าสุด พร้อมบอกเวลาของข้อมูล"]].forEach(([ic, h1, d1], i) => {
    const x = 8.2, y = 2.15 + i * 0.98;
    bubble(s, x, y, 0.62, ic, C.accent6);
    T(s, h1, { x: x + 0.8, y: y - 0.04, w: 3.75, h: 0.4, fontSize: 14.5, bold: true, color: C.text2 });
    T(s, d1, { x: x + 0.8, y: y + 0.35, w: 3.75, h: 0.55, fontSize: 12.5, color: C.accent5 });
  });
  takeaway(s, "ข้อมูลพลังงานจากระบบเดียวกัน — ตัวเลขเดียวกันทั้งบนคอม มือถือ และรายงาน", C.accent3);
  s.addNotes("ส่วนที่สามคือการบริหารพลังงาน ระบบรวมข้อมูลมิเตอร์ทุก 15 นาที แสดงการใช้ไฟวันนี้ กำลังไฟตอนนี้ และค่าไฟ เทียบกับเมื่อวานช่วงเวลาเดียวกัน แยกรายหน่วยงานพร้อมเป้าหมาย และแสดงการใช้ไฟช่วงที่ไม่ได้ผลิตเป็นตัวเงิน เพื่อลดการสูญเปล่าได้ตรงจุด บนมือถือดูภาพรวมล่าสุดได้แม้ไม่มีสัญญาณ โดยบอกเวลาของข้อมูลกำกับเสมอ");

  // ════════ 15 ก่อน–หลัง ════════
  s = pres.addSlide({ masterName: "Content", sectionTitle: "ผลลัพธ์" });
  head(s, "05  ·  ผลลัพธ์: เทียบก่อน–หลัง", "ทุกขั้นที่เคยรอเป็นวัน เกิดขึ้นทันทีที่ช่างกดส่ง");
  track(s, 4);
  const ba = [
    ["รู้ว่ารอบไหนขาดตรวจ", "ตอนรวบรวมเอกสาร", "ทันทีที่ปิดรอบ"],
    ["ค่าผิดปกติถึงหัวหน้างาน", "เมื่อมีคนเปิดแฟ้ม", "ทันทีที่ส่งผล (L1)"],
    ["เปิดใบแจ้งซ่อม", "เขียนใบแยกอีกรอบ", "อัตโนมัติ ทันทีที่ส่งผล"],
    ["บันทึกค่าลงระบบ", "จดกระดาษ แล้วคีย์ซ้ำ", "ครั้งเดียว · ค่า SCADA ลงให้เอง"],
    ["ทำรายงานประจำวัน / เดือน", "รวบรวมและพิมพ์ด้วยมือ", "คลิกเดียว ได้ PDF / Excel"],
    ["ตรวจในจุดอับสัญญาณ", "กลับมาเขียนที่สำนักงาน", "ตรวจในแอป ส่งเองเมื่อมีสัญญาณ"],
  ];
  const rows = [[
    { text: "ขั้นตอน", options: { bold: true, color: C.background1, fill: { color: C.text2 } } },
    { text: "ก่อน · ใบตรวจกระดาษ", options: { bold: true, color: C.background1, fill: { color: C.accent2 } } },
    { text: "หลัง · E-Checksheet", options: { bold: true, color: C.background1, fill: { color: C.accent3 } } },
  ]];
  ba.forEach(([k, a, b], i) => rows.push([
    { text: k, options: { bold: true, color: C.text2, fill: { color: i % 2 ? C.background1 : C.background2 } } },
    { text: a, options: { color: C.accent5, fill: { color: i % 2 ? C.background1 : C.background2 } } },
    { text: b, options: { bold: true, color: C.accent3, fill: { color: i % 2 ? C.background1 : C.background2 } } },
  ]));
  s.addTable(rows, { x: MX, y: 2.05, w: CW, colW: [3.7, 4.0, 4.43], rowH: 0.55, fontSize: 15, valign: "middle", margin: [0, 0.18, 0, 0.18],
    border: { type: "solid", pt: 0.75, color: "D5DCEB" }, objectName: "ตารางเทียบก่อนหลัง" });
  takeaway(s, "ผลลัพธ์หลัก: เวลาจากเกิดปัญหา ถึงคนที่ต้องรู้ ลดจากหลักวัน เหลือหลักนาที", C.accent3);
  s.addNotes("เมื่อเทียบก่อนและหลัง ทุกขั้นตอนที่เดิมต้องรอคนรวบรวม เปิดแฟ้ม หรือคีย์ซ้ำ เกิดขึ้นทันทีที่ช่างกดส่ง การรู้ว่าขาดตรวจ ค่าผิดปกติถึงหัวหน้า การเปิดใบแจ้งซ่อม การบันทึกค่า การทำรายงาน และการตรวจในจุดอับสัญญาณ ผลลัพธ์หลักคือเวลาจากเกิดปัญหาจนถึงคนที่ต้องรู้ลดจากหลักวันเหลือหลักนาที");

  // ════════ 16 ประโยชน์ QCDSM ════════
  s = pres.addSlide({ masterName: "Content", sectionTitle: "ผลลัพธ์" });
  head(s, "05  ·  ประโยชน์ที่ได้รับ", "ประโยชน์ครบทุกด้าน Q · C · D · S · M");
  track(s, 4);
  const q = [
    ["Q", "คุณภาพ", I.check_w, "ข้อมูลถูกต้อง ไม่มีการคีย์ซ้ำ · ตรวจเกณฑ์ทุกค่าอัตโนมัติ · ใบตรวจเป็นมาตรฐานเดียว"],
    ["C", "ต้นทุน", I.coins_w, "ลดกระดาษและเวลางานเอกสาร · เห็นการใช้ไฟช่วงไม่ผลิตเป็นบาท เพื่อลดค่าไฟ"],
    ["D", "เวลา / ส่งมอบ", I.timer_w, "รู้ปัญหาและแจ้งซ่อมภายในนาที · รายงานพร้อมใช้คลิกเดียว"],
    ["S", "ความปลอดภัย", I.shield_w, "ค่าผิดปกติถึงผู้รับผิดชอบทันที ก่อนเกิดเหตุ · มีหลักฐานการตรวจครบสำหรับ Audit"],
    ["M", "ขวัญกำลังใจ", I.heart_w, "ช่างลดงานเอกสาร มีเวลาดูแลเครื่องมากขึ้น · ผลงานการตรวจมองเห็นได้"],
  ];
  q.forEach(([l, t, ic, d], i) => {
    const w = 2.3, g = 0.157, x = MX + i * (w + g), y = 2.1;
    card(s, x, y, w, 3.95, { fill: C.background1, line: "D5DCEB", shadow: true });
    T(s, l, { x, y: y + 0.2, w, h: 0.75, fontSize: 40, bold: true, color: C.accent3, align: "center", valign: "middle" });
    T(s, t, { x, y: y + 0.95, w, h: 0.42, fontSize: 16, bold: true, color: C.text2, align: "center" });
    bubble(s, x + (w - 0.62) / 2, y + 1.45, 0.62, ic, C.accent3);
    T(s, d, { x: x + 0.2, y: y + 2.2, w: w - 0.4, h: 1.65, fontSize: 12.5, color: C.text1 });
  });
  s.addNotes("ประโยชน์ที่ได้ครบทุกด้าน ด้านคุณภาพ ข้อมูลถูกต้องไม่มีการคีย์ซ้ำ ด้านต้นทุน ลดกระดาษและเวลางานเอกสาร และเห็นการใช้ไฟช่วงไม่ผลิตเป็นตัวเงิน ด้านเวลา รู้ปัญหาและแจ้งซ่อมภายในนาที ด้านความปลอดภัย ค่าผิดปกติถึงผู้รับผิดชอบก่อนเกิดเหตุ และมีหลักฐานการตรวจครบ ด้านขวัญกำลังใจ ช่างลดงานเอกสารและมีเวลาดูแลเครื่องมากขึ้น");

  // ════════ 17 ใครใช้อะไร ════════
  pres.addSection({ title: "การนำไปใช้" });
  s = pres.addSlide({ masterName: "Content", sectionTitle: "การนำไปใช้" });
  head(s, "06  ·  การนำไปใช้งานจริง", "ผู้ใช้แต่ละระดับ ใช้ระบบอย่างไรในงานประจำวัน");
  track(s, 5);
  const roles = [
    [I.tool_w, "ช่างตรวจ", "แอป E-Check บนมือถือ", ["เปิดงานของฉัน ดูรอบที่ต้องตรวจ", "สแกน QR → กรอก → ถ่ายรูป → ส่ง", "จดมิเตอร์ / แจ้งปัญหาเครื่อง"]],
    [I.user_w, "หัวหน้างาน", "แดชบอร์ด + แจ้งเตือน", ["รับแจ้งเตือนค่าผิดปกติ (L1)", "ติดตามรอบเลยกำหนด / ขาดตรวจ", "อนุมัติ · ลงนามใบบันทึก"]],
    [I.crown_w, "ผู้จัดการ / ผู้บริหาร", "ภาพรวม + จอห้องควบคุม", ["ดูภาพรวมทุกโรงงาน / พลังงาน", "รับเรื่องวิกฤต (L3)", "ใช้รายงานประกอบการตัดสินใจ"]],
    [I.settings_w, "ผู้ดูแลระบบ", "หน้าตั้งค่าระบบ", ["จัดการเครื่องจักร แบบฟอร์ม รอบตรวจ", "จัดการผู้ใช้ และเครื่องมือถือ", "ตรวจการเชื่อมต่อ SCADA / มิเตอร์"]],
  ];
  roles.forEach(([ic, r, tool, items], i) => {
    const w = 2.9, g = 0.177, x = MX + i * (w + g), y = 2.05;
    card(s, x, y, w, 4.0, { fill: C.background2 });
    bubble(s, x + 0.25, y + 0.25, 0.72, ic, C.text2);
    T(s, r, { x: x + 0.25, y: y + 1.07, w: w - 0.4, h: 0.42, fontSize: 17, bold: true, color: C.text2, valign: "middle" });
    T(s, tool, { x: x + 0.25, y: y + 1.48, w: w - 0.4, h: 0.36, fontSize: 12.5, color: C.accent1, bold: true });
    T(s, items.map((t, k) => ({ text: t, options: { bullet: true, breakLine: k < items.length - 1 } })), { x: x + 0.25, y: y + 1.98, w: w - 0.45, h: 2.0, fontSize: 13.5, color: C.text1, paraSpaceAfter: 8 });
  });
  takeaway(s, "ทุกระดับใช้ข้อมูลชุดเดียวกัน — ไม่ต้องรวบรวมหรือส่งต่อเอกสารระหว่างกันอีก");
  s.addNotes("ในการใช้งานจริง ผู้ใช้แต่ละระดับใช้ระบบต่างกัน ช่างใช้แอป E-Check บนมือถือ เปิดงานของฉัน สแกน QR กรอกและส่ง หัวหน้างานใช้แดชบอร์ดและรับแจ้งเตือน ติดตามรอบที่เลยกำหนดและอนุมัติลงนาม ผู้จัดการดูภาพรวมทุกโรงงานและพลังงาน รับเรื่องวิกฤต และใช้รายงานประกอบการตัดสินใจ ผู้ดูแลระบบจัดการเครื่องจักร แบบฟอร์ม ผู้ใช้ และตรวจการเชื่อมต่อ");

  // ════════ 18 ขั้นตอนการนำไปใช้ + ขยายผล ════════
  s = pres.addSlide({ masterName: "Content", sectionTitle: "การนำไปใช้" });
  head(s, "06  ·  ขั้นตอนนำไปใช้และการขยายผล", "เริ่มใช้ได้ใน 5 ขั้น และขยายไปพื้นที่อื่นด้วยวิธีเดียวกัน");
  track(s, 5);
  const roll = [
    [I.server_w, "ติดตั้งเซิร์ฟเวอร์", "เครื่องเดียวในเครือข่ายโรงงาน"],
    [I.qr_w, "ลงทะเบียนเครื่อง + ติด QR", "เครื่องจักร แบบฟอร์ม รอบตรวจ"],
    [I.phone_w, "ติดตั้งแอปบนมือถือ", "ดาวน์โหลดจากเซิร์ฟเวอร์ สแกน QR ตั้งค่า"],
    [I.book_w, "อบรม + คู่มือ", "คู่มือมีภาพประกอบ ทีละขั้น"],
    [I.check_w, "ใช้งานจริง + ติดตามผล", "ดูอัตราตรวจตรงเวลา ปรับตามผลตอบรับ"],
  ];
  roll.forEach(([ic, h1, d1], i) => {
    const w = 2.25, g = 0.22, x = MX + i * (w + g), y = 2.1;
    card(s, x, y, w, 2.45, { fill: C.background1, line: "D5DCEB", shadow: true });
    num(s, x + 0.18, y + 0.18, 0.42, i + 1, C.accent1, C.background1, 13);
    bubble(s, x + (w - 0.7) / 2, y + 0.3, 0.7, ic, C.text2);
    T(s, h1, { x: x + 0.12, y: y + 1.08, w: w - 0.24, h: 0.7, fontSize: 14, bold: true, color: C.text2, align: "center", valign: "middle" });
    T(s, d1, { x: x + 0.15, y: y + 1.8, w: w - 0.3, h: 0.58, fontSize: 11.5, color: C.accent5, align: "center" });
    if (i < 4) arrowR(s, x + w + 0.02, y + 1.07, g - 0.04, "9AA6C2");
  });
  T(s, "แผนขยายผล", { x: MX, y: 4.72, w: 4, h: 0.4, fontSize: 17, bold: true, color: C.text2 });
  [[I.factory_w, "ขยายไปทุกพื้นที่และทุกโรงงาน", "ใช้แม่แบบใบตรวจเดิม เพิ่มเครื่องและพื้นที่ได้เอง"], [I.chart_w, "ใช้ข้อมูลทำนายล่วงหน้า", "แนวโน้มและกราฟควบคุม → วางแผนซ่อมก่อนเสีย"], [I.leaf_w, "ลดพลังงานตามเป้าหมาย", "ใช้ข้อมูลรายหน่วยงานตั้งเป้าและติดตามผล"]].forEach(([ic, h1, d1], i) => {
    const w = 3.95, x = MX + i * (w + 0.13), y = 5.15;
    card(s, x, y, w, 1.1, { fill: C.background2 });
    bubble(s, x + 0.18, y + 0.2, 0.68, ic, C.accent3);
    T(s, h1, { x: x + 1.02, y: y + 0.12, w: w - 1.15, h: 0.42, fontSize: 14, bold: true, color: C.text2, valign: "middle" });
    T(s, d1, { x: x + 1.02, y: y + 0.52, w: w - 1.15, h: 0.5, fontSize: 12, color: C.accent5 });
  });
  s.addNotes("การนำไปใช้มี 5 ขั้น ติดตั้งเซิร์ฟเวอร์เครื่องเดียวในเครือข่ายโรงงาน ลงทะเบียนเครื่องจักรและติด QR ติดตั้งแอปบนมือถือโดยดาวน์โหลดจากเซิร์ฟเวอร์และสแกน QR ตั้งค่า อบรมพร้อมคู่มือที่มีภาพประกอบ แล้วใช้งานจริงและติดตามผล แผนขยายผลคือขยายไปทุกพื้นที่และโรงงาน ใช้ข้อมูลแนวโน้มทำนายและวางแผนซ่อมก่อนเสีย และใช้ข้อมูลพลังงานรายหน่วยงานตั้งเป้าลดการใช้พลังงาน");

  // ════════ 19 สรุป ════════
  pres.addSection({ title: "สรุป" });
  s = pres.addSlide({ masterName: "Dark", sectionTitle: "สรุป" });
  head(s, "สรุป", "จากใบตรวจกระดาษ สู่ข้อมูลที่ใช้ตัดสินใจได้ทันที");
  track(s, 5, true);
  const sum = [
    ["ปัญหา", "ผลตรวจถึงผู้ตัดสินใจช้าเป็นวัน เพราะข้อมูลอยู่บนกระดาษ ระบบแยกกัน และหน้างานไม่มีสัญญาณ"],
    ["แนวทาง", "ระบบเดียวปิดวงจรการตรวจ: บันทึกที่จุดตรวจ · เตือนอัตโนมัติ · เชื่อม SCADA / CMMS / พลังงาน · แอปออฟไลน์"],
    ["ผลลัพธ์", "ทุกขั้นที่เคยรอเป็นวัน เกิดขึ้นทันทีที่ช่างกดส่ง และได้ประโยชน์ครบ Q · C · D · S · M"],
    ["ขั้นต่อไป", "ขยายผลทุกพื้นที่ ใช้ข้อมูลทำนายเพื่อซ่อมก่อนเสีย และตั้งเป้าลดพลังงานรายหน่วยงาน"],
  ];
  sum.forEach(([k, t], i) => {
    const y = 2.1 + i * 1.02;
    s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x: MX, y, w: CW, h: 0.86, rectRadius: 0.08, fill: { color: "1E3A8A" }, line: { color: "2E4FA8", width: 0.75 }, objectName: nm("sum") });
    T(s, k, { x: MX + 0.3, y, w: 1.8, h: 0.86, fontSize: 18, bold: true, color: "93C5FD", valign: "middle" });
    T(s, t, { x: MX + 2.15, y, w: CW - 2.45, h: 0.86, fontSize: 15.5, color: C.background1, valign: "middle" });
  });
  T(s, "ขอบคุณครับ / ค่ะ  ·  ถาม – ตอบ", { x: MX, y: 6.35, w: CW, h: 0.5, fontSize: 20, bold: true, color: C.background1, align: "center", valign: "middle" });
  s.addNotes("สรุป ปัญหาคือผลตรวจไปถึงผู้ตัดสินใจช้าเป็นวัน แนวทางคือระบบเดียวที่ปิดวงจรการตรวจตั้งแต่จุดตรวจ ผลลัพธ์คือทุกขั้นที่เคยรอเป็นวันเกิดขึ้นทันที และได้ประโยชน์ครบทุกด้าน ขั้นต่อไปคือขยายผลทุกพื้นที่ ใช้ข้อมูลทำนายเพื่อซ่อมก่อนเสีย และตั้งเป้าลดพลังงาน ขอบคุณครับ ยินดีรับคำถามครับ");

  await pres.writeFile({ fileName: OUT });
  await applyTheme(OUT, THEME);
  await thaiFonts(OUT, THEME.headFontFace);
  console.log("wrote", OUT);
})().catch((e) => { console.error(e); process.exit(1); });
