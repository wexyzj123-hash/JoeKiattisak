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
    return render_template("home.html", s=dash.summary(db), k=k, can_rfq=can(g.user, "rfq.manage"), donut_svg=svg, donut_legend=legend, todo=todo)
