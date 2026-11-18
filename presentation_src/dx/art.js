const sharp = require("sharp"); const fs = require("fs");
const out = (name, svg, w, h) => sharp(Buffer.from(svg)).resize(w, h).png().toFile("img/" + name);
// แถบหัว: น้ำเงินเข้มไล่เฉด + ลายเส้นเฉียง
const lines = Array.from({ length: 70 }, (_, i) => `<line x1="${i * 40 - 200}" y1="0" x2="${i * 40 - 80}" y2="170" stroke="#ffffff" stroke-opacity="${i % 3 ? 0.05 : 0.09}" stroke-width="${i % 3 ? 2 : 5}"/>`).join("");
const head = `<svg xmlns="http://www.w3.org/2000/svg" width="2666" height="170" viewBox="0 0 2666 170">
<defs><linearGradient id="g" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="#071E45"/><stop offset="0.55" stop-color="#0E3A7A"/><stop offset="1" stop-color="#1B5DB5"/></linearGradient></defs>
<rect width="2666" height="170" fill="url(#g)"/>${lines}<rect y="160" width="2666" height="10" fill="#0464FB" opacity="0.0"/></svg>`;
// คนเครียด/งานยุ่ง (ก่อนแก้ไข)
const stress = `<svg xmlns="http://www.w3.org/2000/svg" width="400" height="400" viewBox="0 0 400 400">
<ellipse cx="200" cy="378" rx="150" ry="14" fill="#E9B8B8"/>
<rect x="60" y="250" width="280" height="22" rx="6" fill="#8B5E3C"/><rect x="80" y="272" width="16" height="100" fill="#6B4528"/><rect x="304" y="272" width="16" height="100" fill="#6B4528"/>
<g fill="#ffffff" stroke="#9AA6B2" stroke-width="3"><rect x="70" y="170" width="70" height="80" rx="4" transform="rotate(-8 105 210)"/><rect x="78" y="150" width="70" height="90" rx="4" transform="rotate(5 113 195)"/><rect x="262" y="160" width="72" height="90" rx="4" transform="rotate(9 298 205)"/><rect x="250" y="185" width="70" height="66" rx="4" transform="rotate(-6 285 218)"/></g>
<g stroke="#C9D1DA" stroke-width="4"><line x1="92" y1="175" x2="135" y2="178"/><line x1="92" y1="192" x2="130" y2="195"/><line x1="268" y1="182" x2="318" y2="190"/><line x1="268" y1="200" x2="312" y2="207"/></g>
<path d="M140 250 Q150 175 200 168 Q250 175 260 250 Z" fill="#1F4E9D"/><path d="M182 172 L200 205 L218 172 Z" fill="#ffffff"/>
<circle cx="200" cy="128" r="46" fill="#F6C9A0"/><path d="M154 122 Q160 72 205 76 Q248 80 248 122 Q236 98 205 100 Q172 100 154 122 Z" fill="#2B2B2B"/>
<path d="M178 128 l10 6 M222 128 l-10 6" stroke="#2B2B2B" stroke-width="4" stroke-linecap="round"/><path d="M186 154 Q200 144 214 154" stroke="#2B2B2B" stroke-width="4" fill="none" stroke-linecap="round"/>
<path d="M160 205 Q130 160 150 120" stroke="#F6C9A0" stroke-width="18" fill="none" stroke-linecap="round"/><path d="M240 205 Q270 160 250 120" stroke="#F6C9A0" stroke-width="18" fill="none" stroke-linecap="round"/>
<path d="M255 98 q8 14 0 22 q-8 -8 0 -22 Z" fill="#5AB4F0"/><path d="M146 90 q7 12 0 19 q-7 -7 0 -19 Z" fill="#5AB4F0"/>
<g fill="#E53935" font-family="Arial" font-weight="bold"><text x="282" y="80" font-size="58">!</text><text x="305" y="60" font-size="44">!</text><text x="96" y="78" font-size="46">?</text></g>
<g stroke="#E53935" stroke-width="5" stroke-linecap="round"><path d="M120 40 q10 -10 20 0 q10 10 20 0"/></g></svg>`;
// พนักงาน AISIN ชุดยูนิฟอร์มสีน้ำเงิน ชูนิ้วโป้ง
const staff = `<svg xmlns="http://www.w3.org/2000/svg" width="300" height="420" viewBox="0 0 300 420">
<ellipse cx="150" cy="404" rx="100" ry="12" fill="#B7D7A8"/>
<rect x="104" y="300" width="38" height="96" rx="10" fill="#17336B"/><rect x="158" y="300" width="38" height="96" rx="10" fill="#17336B"/>
<rect x="96" y="384" width="50" height="18" rx="8" fill="#222"/><rect x="154" y="384" width="50" height="18" rx="8" fill="#222"/>
<path d="M82 300 Q78 190 150 182 Q222 190 218 300 Z" fill="#1F5BC4"/><path d="M130 184 L150 222 L170 184 Z" fill="#ffffff"/><line x1="150" y1="222" x2="150" y2="300" stroke="#174A9E" stroke-width="4"/>
<rect x="164" y="236" width="36" height="22" rx="3" fill="#ffffff"/><text x="182" y="252" font-family="Arial" font-weight="bold" font-size="11" fill="#1F5BC4" text-anchor="middle">AISIN</text>
<path d="M88 214 Q52 246 66 288" stroke="#1F5BC4" stroke-width="28" fill="none" stroke-linecap="round"/><circle cx="68" cy="292" r="16" fill="#F6C9A0"/>
<path d="M212 214 Q252 196 258 150" stroke="#1F5BC4" stroke-width="28" fill="none" stroke-linecap="round"/><circle cx="258" cy="140" r="18" fill="#F6C9A0"/><rect x="252" y="104" width="12" height="30" rx="6" fill="#F6C9A0"/>
<circle cx="150" cy="130" r="50" fill="#F6C9A0"/><path d="M98 122 Q100 70 150 72 Q200 70 202 122 Q190 96 150 96 Q110 96 98 122 Z" fill="#2B2B2B"/>
<path d="M96 104 Q150 58 204 104 L206 112 Q150 84 94 112 Z" fill="#1F5BC4"/><rect x="92" y="104" width="116" height="12" rx="6" fill="#174A9E"/>
<circle cx="132" cy="132" r="5" fill="#2B2B2B"/><circle cx="168" cy="132" r="5" fill="#2B2B2B"/><path d="M128 152 Q150 172 172 152" stroke="#2B2B2B" stroke-width="5" fill="none" stroke-linecap="round"/>
<circle cx="120" cy="150" r="7" fill="#F4A6A6" opacity="0.7"/><circle cx="180" cy="150" r="7" fill="#F4A6A6" opacity="0.7"/></svg>`;
(async () => {
  await out("header.png", head, 2666, 170);
  await out("stress.png", stress, 600, 600);
  await out("staff.png", staff, 450, 630);
  console.log("ok");
})();
