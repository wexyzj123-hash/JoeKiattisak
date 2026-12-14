"""envstore/views/store.py — ยอดคงเหลือสโตร์กลาง, ประวัติ, รับเข้า, จ่ายออก"""
from __future__ import annotations

from flask import Blueprint, abort, flash, g, redirect, render_template, request

from .. import items, ledger
from ..db import get_db
from ..security import permission_required

bp = Blueprint("store", __name__)


def _rows(db):
    bals = ledger.balances(db)
    out = []
    for it in items.list_items(db):
        b = bals.get(it["id"], 0)
        out.append({"item": it, "balance": b, "min": items.effective_min(it), "status": ledger.status(it, b), "bar": ledger.bar(it, b)})
    return out


@bp.route("/store")
@permission_required("store.view")
def index():
    return render_template("store.html", rows=_rows(get_db()))


@bp.route("/store/items/<int:item_id>")
@permission_required("store.view")
def item_history(item_id):
    db = get_db()
    it = db.execute("SELECT * FROM items WHERE id=?", (item_id,)).fetchone()
    if it is None:
        abort(404)
    b = ledger.balance(db, item_id)
    return render_template("item_history.html", item=it, balance=b, status=ledger.status(it, b), moves=ledger.history(db, item_id))


def _units(db) -> list[str]:
    """หน่วยงานจากฐานข้อมูล: ตู้ฉุกเฉิน ทะเบียนผู้ตรวจ และผู้ใช้ระบบ (ไม่ซ้ำ เรียงตามชื่อ)"""
    rows = db.execute("SELECT unit FROM cabinets WHERE unit<>'' UNION SELECT unit FROM inspectors WHERE unit<>'' AND active=1 UNION SELECT unit FROM users WHERE unit<>'' ORDER BY 1").fetchall()
    return [r[0] for r in rows]


def _recipient(db, units: list[str]) -> str:
    """ผู้รับจากหน้าจ่ายออก: ต้องเลือกหน่วยงาน (และคนในทะเบียนถ้าระบุ) จากฐานข้อมูลเท่านั้น → ข้อความเก็บในบัญชีเคลื่อนไหว"""
    unit = (request.form.get("unit") or "").strip()
    emp = (request.form.get("employee_id") or "").strip()
    if units and unit not in units:
        raise ValueError("ต้องเลือกหน่วยงานผู้รับจากรายการ")
    if not units and unit:
        raise ValueError("ไม่พบหน่วยงานนี้ในระบบ")
    who = ""
    if emp:
        ins = db.execute("SELECT * FROM inspectors WHERE employee_id=? AND active=1", (emp,)).fetchone()
        if ins is None:
            raise ValueError("ไม่พบผู้รับในทะเบียนพนักงาน")
        if unit and (ins["unit"] or "").strip() and ins["unit"].strip() != unit:
            raise ValueError("ผู้รับไม่ได้อยู่ในหน่วยงานที่เลือก")
        who = f"{ins['employee_id']} {ins['name']}"
    return " · ".join(x for x in (unit, who) if x)[:100]


def _move_form(kind: str):
    db = get_db()
    units = _units(db) if kind == "issue" else []
    if request.method == "POST":
        try:
            item_id = ledger.ascii_int(request.form.get("item_id", ""))
            if item_id is None:
                raise ValueError("ไม่พบรายการอุปกรณ์")
            it = db.execute("SELECT * FROM items WHERE id=? AND active=1", (item_id,)).fetchone()
            if it is None:
                raise ValueError("ไม่พบรายการอุปกรณ์")
            qty = ledger.parse_qty(request.form.get("qty"))
            note = (request.form.get("note") or "").strip()[:300]
            if kind == "receive":
                ledger.receive(db, item_id, qty, user_id=g.user["id"], note=note)
                flash(f"รับเข้า {it['name_th']} {qty:,} {it['unit']} แล้ว")
            else:
                to_whom = _recipient(db, units)
                ledger.issue(db, item_id, qty, user_id=g.user["id"], note=note, to_whom=to_whom)
                flash(f"จ่ายออก {it['name_th']} {qty:,} {it['unit']}" + (f" ให้ {to_whom}" if to_whom else "") + " แล้ว")
            return redirect(f"/store/{kind}")
        except ledger.InsufficientStock as exc:
            flash(f"จ่ายไม่ได้ — คงเหลือเพียง {exc.balance:,} (ต้องการจ่ายมากกว่าที่มี)")
        except ValueError as exc:
            flash(str(exc))
    bals = ledger.balances(db)
    open_rfq = {}
    if kind == "receive":
        for r in db.execute("SELECT l.item_id, r.id, r.number FROM rfq_lines l JOIN rfqs r ON r.id=l.rfq_id WHERE r.status='sent' AND l.received_qty < l.qty"):
            open_rfq.setdefault(r["item_id"], []).append((r["id"], r["number"]))
    people = db.execute("SELECT employee_id, name, unit FROM inspectors WHERE active=1 ORDER BY unit, name").fetchall() if kind == "issue" else []
    return render_template("move_form.html", kind=kind, items=items.list_items(db), bals=bals, open_rfq=open_rfq, units=units, people=people)


@bp.route("/store/receive", methods=["GET", "POST"])
@permission_required("store.move")
def receive():
    return _move_form("receive")


@bp.route("/store/issue", methods=["GET", "POST"])
@permission_required("store.move")
def issue():
    return _move_form("issue")


@bp.route("/store/count", methods=["GET", "POST"])
@permission_required("store.move")
def count():
    from datetime import date
    from .. import counts
    db = get_db()
    rows = items.list_items(db)
    if request.method == "POST":
        entries = {it["id"]: request.form.get(f"counted_{it['id']}", "") for it in rows}
        reasons = {it["id"]: request.form.get(f"reason_{it['id']}", "") for it in rows}
        shown = {it["id"]: ledger.ascii_int(request.form.get(f"sys_{it['id']}", "")) for it in rows}
        cid, errors = counts.record_count(db, entries, reasons=reasons, user_id=g.user["id"], count_date=date.today().isoformat(), expected=shown)
        if errors:
            for e in errors:
                flash(e)
        else:
            n = db.execute("SELECT COUNT(*) FROM stock_count_lines WHERE count_id=? AND movement_id IS NOT NULL", (cid,)).fetchone()[0]
            flash(f"บันทึกการนับแล้ว — ปรับยอด {n} รายการ")
            return redirect(f"/store/counts/{cid}")
    return render_template("count.html", items=rows, bals=ledger.balances(db), form=request.form)


@bp.route("/store/counts")
@permission_required("store.view")
def counts_list():
    rows = get_db().execute(
        "SELECT c.*, u.name AS user_name, (SELECT COUNT(*) FROM stock_count_lines l WHERE l.count_id=c.id) AS n_lines, "
        "(SELECT COUNT(*) FROM stock_count_lines l WHERE l.count_id=c.id AND l.movement_id IS NOT NULL) AS n_diff "
        "FROM stock_counts c LEFT JOIN users u ON u.id=c.user_id ORDER BY c.id DESC LIMIT 100").fetchall()
    return render_template("counts_list.html", rows=rows)


@bp.route("/store/counts/<int:count_id>")
@permission_required("store.view")
def count_detail(count_id):
    db = get_db()
    c = db.execute("SELECT c.*, u.name AS user_name FROM stock_counts c LEFT JOIN users u ON u.id=c.user_id WHERE c.id=?", (count_id,)).fetchone()
    if c is None:
        abort(404)
    lines = db.execute("SELECT l.*, i.name_th, i.unit, m.reason FROM stock_count_lines l JOIN items i ON i.id=l.item_id "
                       "LEFT JOIN movements m ON m.id=l.movement_id WHERE l.count_id=? ORDER BY i.sort, i.id", (count_id,)).fetchall()
    return render_template("count_detail.html", c=c, lines=lines)
