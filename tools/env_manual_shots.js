// จับภาพหน้าจอ Environment Store สำหรับคู่มือ — ใช้: node tools/env_manual_shots.js <โฟลเดอร์ภาพ> (ต้องเปิด tools/env_manual_world.py ไว้ก่อน)
const { chromium } = require('playwright');
const fs = require('fs');
const BASE = 'http://127.0.0.1:5392';
(async () => {
  const out = process.argv[2]; fs.mkdirSync(out, { recursive: true });
  const b = await chromium.launch();
  async function session(user, vp) {
    const p = await b.newPage({ viewport: vp || { width: 1280, height: 900 } });
    await p.goto(BASE + '/login'); await p.fill('input[name=username]', user); await p.fill('input[name=password]', 'demo-pass-123'); await p.click('button[type=submit]');
    await p.waitForLoadState('networkidle'); return p;
  }
  const shot = async (p, name, url, full = true) => { await p.goto(BASE + url); await p.waitForLoadState('networkidle'); await p.screenshot({ path: `${out}/${name}.png`, fullPage: full }); };
  let p = await b.newPage({ viewport: { width: 1280, height: 800 } }); await p.goto(BASE + '/login'); await p.screenshot({ path: `${out}/login.png` });
  p = await session('admin');
  for (const [n, u] of [['home','/'],['store','/store'],['issue','/store/issue'],['receive','/store/receive'],['count','/store/count'],['cabinets','/cabinets'],['cab-detail','/cabinets/2'],['inspections','/inspections'],
      ['inspection-detail','/inspections/2'],['requisitions','/requisitions'],['requisition-detail','/requisitions/1'],['slip','/slip/1?t=SLIP'],['rfq-suggest','/rfq/suggest'],['control-list','/control-list'],
      ['notifications','/notifications'],['users','/admin/users'],['items','/admin/items'],['cabinets-admin','/admin/cabinets'],['cabinet-edit','/admin/cabinets/2'],['inspectors','/admin/inspectors'],
      ['settings','/admin/settings'],['intake','/intake'],['m365','/admin/m365']]) {
    if (n === 'slip') { await p.goto(BASE + '/requisitions/1'); const href = await p.evaluate(() => { const a = [...document.querySelectorAll('a')].find(x => x.textContent.includes('บิลจ่ายของ')); return a ? a.getAttribute('href') : null; }); if (href) await shot(p, n, href); continue; }
    await shot(p, n, u);
  }
  await p.goto(BASE + '/admin/cabinets/2/qr'); const t = await p.evaluate(() => (document.body.innerText.match(/t=([0-9a-f]+)/) || [])[1]);
  await shot(p, 'cabinet-qr', '/admin/cabinets/2/qr');
  const m = await session('insp1', { width: 390, height: 844 });
  await shot(m, 'inspect-phone', '/inspect/1-C2?t=' + t);
  await b.close();
})();
