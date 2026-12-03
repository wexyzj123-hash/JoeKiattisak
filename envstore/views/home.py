"""envstore/views/home.py — หน้าแรก (แดชบอร์ด)"""
from __future__ import annotations

from flask import Blueprint, g, render_template

from .. import cabdash, dash
from ..db import get_db
from ..perms import can
from ..security import login_required

bp = Blueprint("home", __name__)


def _donut(k: dict):
    """โดนัทสถานะตู้งวดนี้ (สีตามความหมาย: เขียว=ครบ เหลือง=ขาดของ แดง=เกินกำหนด เทา=ยังไม่ส่ง) → (svg, คำอธิบาย)"""
    from markupsafe import Markup
    ok = max(0, k["inspected"] - k["short"])
    notyet = max(0, k["total"] - k["inspected"] - k["overdue"])
    parts = [("ครบ", ok, "#1fa57a"), ("ขาดของ", k["short"], "#f0a020"), ("เกินกำหนด", k["overdue"], "#d64545"), ("ยังไม่ส่ง", notyet, "#8a98ad")]
    total = sum(n for _, n, _ in parts) or 1
    r, c, w = 62, 85, 22
    circ = 2 * 3.141592653589793 * r
    segs, off, legend = "", 0.0, []
    for name, n, color in parts:
        legend.append({"name": name, "n": n, "pct": round(n * 100 / total), "color": color})
        if n:
            ln = circ * n / total
            segs += f'<circle cx="{c}" cy="{c}" r="{r}" fill="none" stroke="{color}" stroke-width="{w}" stroke-dasharray="{ln:.2f} {circ - ln:.2f}" stroke-dashoffset="{-off:.2f}" transform="rotate(-90 {c} {c})"/>'
            off += ln
    label = "สถานะตู้งวดนี้: " + "; ".join(f"{l['name']} {l['n']}" for l in legend)
    svg = (f'<svg class="donut" viewBox="0 0 170 170" width="170" height="170" role="img" aria-label="{label}"><circle cx="{c}" cy="{c}" r="{r}" fill="none" stroke="var(--line)" stroke-width="{w}"/>{segs}'
           f'<text x="{c}" y="{c - 2}" text-anchor="middle" font-size="28" font-weight="700" fill="currentColor">{k["total"]}</text>'
           f'<text x="{c}" y="{c + 16}" text-anchor="middle" font-size="12" fill="currentColor" opacity=".75">ตู้</text></svg>')
    return Markup(svg), legend


def _activity(db, days: int = 30):
    """กราฟแท่งขึ้น/ลงของจำนวนรายการรับเข้า (ขึ้น) และจ่ายออก (ลง) ต่อวัน ย้อนหลัง {days} วัน → (svg, ตารางข้อมูลสำหรับโปรแกรมอ่านจอ, ผลรวม)"""
    from datetime import date, timedelta
    from markupsafe import Markup
    today = date.today()
    start = today - timedelta(days=days - 1)
    got = {r[0]: (r[1], r[2]) for r in db.execute(
        "SELECT date(created_at), SUM(qty>0), SUM(qty<0) FROM movements WHERE date(created_at)>=? GROUP BY 1", (start.isoformat(),))}
    series = [((start + timedelta(days=i)), *(got.get((start + timedelta(days=i)).isoformat(), (0, 0)))) for i in range(days)]
    series = [(d, int(a or 0), int(b or 0)) for d, a, b in series]
    mx = max([max(a, b) for _, a, b in series] + [1])
    W, H, mid, bw = 720, 200, 100, 720 / days
    bars = ""
    for i, (d, a, b) in enumerate(series):
        x = i * bw + bw * .18
        w = bw * .64
        if a:
            h = 86 * a / mx
            bars += f'<rect x="{x:.1f}" y="{mid - h - 2:.1f}" width="{w:.1f}" height="{h:.1f}" rx="3" fill="#1fa57a"><title>{d:%d/%m} รับเข้า {a}</title></rect>'
        if b:
            h = 86 * b / mx
            bars += f'<rect x="{x:.1f}" y="{mid + 2}" width="{w:.1f}" height="{h:.1f}" rx="3" fill="#f0a020"><title>{d:%d/%m} จ่ายออก {b}</title></rect>'
        if not a and not b:
            bars += f'<rect x="{x:.1f}" y="{mid - 1}" width="{w:.1f}" height="2" rx="1" fill="var(--line)"/>'
    ticks = "".join(f'<text x="{i * bw + (2 if i == 0 else bw / 2):.1f}" y="{H - 4}" text-anchor="{"start" if i == 0 else "middle"}" font-size="10" fill="currentColor" opacity=".6">{series[i][0]:%d/%m}</text>' for i in range(0, days, 7))
    svg = (f'<svg class="activity" viewBox="0 0 {W} {H}" role="img" aria-label="จำนวนรายการรับเข้าและจ่ายออกรายวัน {days} วันล่าสุด">'
           f'<line x1="0" y1="{mid}" x2="{W}" y2="{mid}" stroke="var(--line)" stroke-width="1"/>{bars}{ticks}</svg>')
    rows = [(d.strftime("%d/%m/%Y"), a, b) for d, a, b in series if a or b]
    return Markup(svg), rows, (sum(a for _, a, _ in series), sum(b for _, _, b in series))


@bp.route("/")
@login_required
def index():
    db = get_db()
    k = cabdash.kpis(db)
    svg, legend = _donut(k) if k["total"] else (None, [])
    todo = {"review": db.execute("SELECT COUNT(*) FROM intake_rows WHERE status='needs_review'").fetchone()[0],
            "req_open": k["open_req"], "await_sv": k["await_confirm"],
            "req_refill": db.execute("SELECT COUNT(*) FROM requisitions WHERE status='issued'").fetchone()[0],
            "overdue": k["overdue"]}
    activity_svg, activity_rows, activity_total = _activity(db)
    sm = dash.summary(db)
    stock_pct = round((sm["item_count"] - sm["at_min_count"]) * 100 / sm["item_count"]) if sm["item_count"] else 0
    cab_pct = round(k["inspected"] * 100 / k["total"]) if k["total"] else 0
    return render_template("home.html", s=sm, k=k, activity_svg=activity_svg, activity_rows=activity_rows, activity_total=activity_total, stock_pct=stock_pct, cab_pct=cab_pct, can_rfq=can(g.user, "rfq.manage"), can_intake=can(g.user, "intake.manage"), donut_svg=svg, donut_legend=legend, todo=todo)
