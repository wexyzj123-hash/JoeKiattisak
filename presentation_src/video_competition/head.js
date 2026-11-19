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

