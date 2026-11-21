"""envstore/intake.py — ตารางพัก + กฎยอมรับอัตโนมัติ สำหรับผลตรวจที่มาจาก Microsoft Forms (Graph) หรือไฟล์ Excel/CSV

ทุกแถวเข้าตารางพัก (intake_rows) ก่อนเสมอ: ผ่านกฎ → ยอมรับอัตโนมัติ (สร้างผลตรวจแบบเดียวกับกรอกบนเว็บ รอ SV ยืนยัน)
ไม่ผ่าน → needs_review ค้างให้เจ้าหน้าที่ตัดสินพร้อมเหตุผล (ไม่หายเงียบ) · ผลตรวจจาก Forms ไม่ตัดสต็อกเอง"""
from __future__ import annotations

import hashlib
import io
import json
import re
import zipfile
from datetime import date, datetime, timedelta

from . import appsettings, cabinets, inspections, inspectors, notify
from .ledger import MAX_QTY, ascii_int, txn

MAX_PAYLOAD = 100_000
MAX_FIELD = 300
FLOOD_LIMIT, FLOOD_MINUTES = 5, 10
COND_MAP = {"ok": "ok", "ปกติ": "ok", "damaged": "damaged", "ชำรุด": "damaged", "missing": "missing", "ไม่มีในตู้": "missing", "ไม่มี": "missing"}
ALIASES = {
    "employee_id": {"employeeid", "empid", "รหัสพนักงาน"},
    "name": {"fullname", "name", "ชื่อ-นามสกุล", "ชื่อนามสกุล", "ชื่อ"},
    "cabinet_code": {"cabinetcode", "cabinet", "ตู้ที่ตรวจ", "ตู้", "รหัสตู้"},
    "qr_token": {"qrtoken", "token", "รหัสยืนยันจากqr", "รหัสยืนยัน", "รหัสยืนยันจากqrกรอกให้อัตโนมัติ"},
    "note": {"note", "หมายเหตุ", "หมายเหตุปัญหาที่พบ"},
    "checks": {"checks", "องค์ประกอบ", "องค์ประกอบมาตรฐาน", "ข้อที่เรียบร้อย"},
    "submitted_at": {"submittedat", "completiontime", "created", "เวลาส่ง", "เวลาที่ส่ง"},
}


def _k(text) -> str:
    return re.sub(r"[\s_()（）:]+", "", str(text or "").strip().lower())


def _clip(v) -> str:
    if v is None:
        return ""
    if isinstance(v, (datetime, date)):
        return v.isoformat(sep=" ") if isinstance(v, datetime) else v.isoformat()
    return str(v).strip()[:MAX_FIELD]


def _short(name: str) -> str:
    return re.split(r"[\s(]", name.strip(), maxsplit=1)[0]


def normalize(db, raw: dict) -> dict:
    """คอลัมน์/ฟิลด์ที่ได้มา (ชื่อภาษาอังกฤษหรือไทย) → โครงมาตรฐาน; ค่าทั้งหมดยังเป็นข้อความดิบ (ตรวจชนิดทีหลัง)"""
    n = {"employee_id": "", "name": "", "cabinet_code": "", "qr_token": "", "note": "", "checks": "", "submitted_at": "", "counts": {}, "conditions": {}}
    its = db.execute("SELECT id, code, name_th FROM items").fetchall()
    by_code = {_k(i["code"]).replace("-", ""): i["id"] for i in its}
    by_short = {_k(_short(i["name_th"])): i["id"] for i in its}
    for key, val in raw.items():
        kk, v = _k(key), _clip(val)
        field = next((f for f, al in ALIASES.items() if kk in al), None)
        if field:
            n[field] = v
            continue
        m = re.fullmatch(r"(cnt|cond)(eq\d+)", kk)
        if m and m.group(2) in by_code:
            (n["counts"] if m.group(1) == "cnt" else n["conditions"])[by_code[m.group(2)]] = v
            continue
        if kk.startswith("สภาพ"):
            for s, iid in by_short.items():
                if kk[len("สภาพ"):].startswith(s):
                    n["conditions"][iid] = v
                    break
            continue
        for s, iid in by_short.items():
            if s and kk.startswith(s):
                n["counts"][iid] = v
                break
    return n


def _parse_dt(text: str):
    text = (text or "").strip().replace("Z", "")
    for f in (None, "%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%d/%m/%Y %H:%M:%S", "%d/%m/%Y %H:%M", "%d/%m/%Y"):
        try:
            return datetime.fromisoformat(text) if f is None else datetime.strptime(text, f)
        except ValueError:
            continue
    return None


def _checks_keys(text: str) -> list[str]:
    parts = [p.strip() for p in re.split(r"[;,\n]", text or "") if p.strip()]
    out = []
    for key, label in inspections.CHECKS:
        if any(p == key or p in label or label in p for p in parts):
            out.append(key)
    return out


def evaluate(db, n: dict, now: datetime, secret: str):
    """คืน (hard, soft, ctx): hard = ข้อมูลไม่ครบ/ผิดโครงสร้าง (ยอมรับด้วยมือไม่ได้), soft = ไม่ผ่านกฎความน่าเชื่อถือ (เจ้าหน้าที่อนุมัติด้วยมือได้)"""
    hard, soft, ctx = [], [], {}
    cab = db.execute("SELECT * FROM cabinets WHERE lower(code)=lower(?) AND active=1", (n["cabinet_code"],)).fetchone() if n["cabinet_code"] else None
    if cab is None:
        hard.append("ไม่พบตู้ตามรหัสที่กรอก")
        return hard, soft, ctx
    sub = _parse_dt(n["submitted_at"])
    if sub is None:
        soft.append("ไม่พบเวลาส่งที่อ่านได้ (ใช้เวลาที่ดึงเข้าระบบ)")
        sub = now
    ctx.update(cab=cab, sub=sub)
    std = cabinets.standard(db, cab["id"])
    counts, conds = {}, {}
    for s in std:
        raw = n["counts"].get(s["item_id"], "")
        v = ascii_int(raw)
        if v is None or v > MAX_QTY:
            hard.append(f"{_short(s['name_th'])}: จำนวนไม่ถูกต้อง ({raw[:20]!r})")
            continue
        counts[s["item_id"]] = str(v)
        if v > max(20 * s["required_qty"], 1000):
            soft.append(f"{_short(s['name_th'])}: จำนวนผิดปกติ ({v:,})")
        if not s["consumable"]:
            c = COND_MAP.get(n["conditions"].get(s["item_id"], "").strip().lower(), COND_MAP.get(n["conditions"].get(s["item_id"], "").strip()))
            if c is None:
                hard.append(f"{_short(s['name_th'])}: สภาพไม่ถูกต้อง")
            else:
                conds[s["item_id"]] = c
    if not std:
        hard.append("ตู้นี้ยังไม่มีรายการมาตรฐาน")
    ctx.update(counts=counts, conds=conds, checks=_checks_keys(n["checks"]))
    ins = inspectors.find(db, n["employee_id"])
    if ins is None or not ins["active"]:
        soft.append("รหัสพนักงานไม่อยู่ในทะเบียนผู้มีสิทธิ์ตรวจ")
    elif ins["unit"] and ins["unit"].strip() != (cab["unit"] or "").strip():
        soft.append("ผู้ตรวจไม่ได้อยู่ในหน่วยงานของตู้นี้")
    ctx["inspector"] = ins
    if not cabinets.token_ok(secret, cab["code"], n["qr_token"], sub.date()):
        soft.append("รหัสยืนยัน QR/รหัสตู้ไม่ถูกต้องหรือหมดอายุ")
    if cabinets.period_of(sub.date()) not in (cabinets.period_of(now.date()), cabinets.prev_period(now.date())):
        soft.append("เวลาส่งอยู่นอกงวดตรวจปัจจุบัน")
    since = (now - timedelta(minutes=FLOOD_MINUTES)).strftime("%Y-%m-%d %H:%M:%S")
    if n["employee_id"] and db.execute("SELECT COUNT(*) FROM intake_rows WHERE employee_id=? AND received_at>=?", (n["employee_id"], since)).fetchone()[0] > FLOOD_LIMIT:
        soft.append("ส่งถี่ผิดปกติจากรหัสพนักงานเดียวกัน")
    if db.execute("SELECT 1 FROM inspections WHERE cabinet_id=? AND period=? AND status='confirmed'", (cab["id"], cabinets.period_of(sub.date()))).fetchone():
        soft.append("งวดนี้ SV ยืนยันผลตรวจของตู้นี้ไปแล้ว")
    return hard, soft, ctx


def _audit_flag(db, external_id: str) -> int:
    pct = appsettings.get_int(db, "audit_pct", 0, 100)
    return 1 if int(hashlib.sha256(external_id.encode()).hexdigest()[:8], 16) % 100 < pct else 0


def _create(db, row, n, ctx, force_by=None) -> tuple[int, list[str]]:
    ins = ctx["inspector"]
    name = (ins["name"] if ins else "") or n["name"] or n["employee_id"]
    return inspections.submit(db, ctx["cab"]["id"], None, ctx["counts"], ctx["conds"], ctx["checks"], n["note"], today=ctx["sub"].date(), source="forms",
                              employee_id=n["employee_id"], inspector_name=name, submitted_at=ctx["sub"].strftime("%Y-%m-%d %H:%M:%S"), audit_flag=_audit_flag(db, row["external_id"]))


def _review(db, row_id: int, reasons: list[str], code: str) -> None:
    db.execute("UPDATE intake_rows SET status='needs_review', reason=? WHERE id=?", ("; ".join(reasons)[:500], row_id))
    notify.push(db, notify.roles(db, "storekeeper", "admin"), f"ผลตรวจจาก Forms ตู้ {code or '?'} ค้างรอตัดสิน: {reasons[0][:80]}", "/intake", f"intake-review-{row_id}", teams=True)


def process_row(db, row_id: int, secret: str, now: datetime | None = None) -> str:
    now = now or datetime.now()
    with txn(db):
        row = db.execute("SELECT * FROM intake_rows WHERE id=? AND status='pending'", (row_id,)).fetchone()
        if row is None:
            return "skipped"
        try:
            n = normalize(db, json.loads(row["payload"]))
        except (ValueError, TypeError):
            _review(db, row_id, ["อ่านข้อมูลแถวไม่ได้"], "")
            return "needs_review"
        db.execute("UPDATE intake_rows SET employee_id=?, cabinet_code=?, submitted_at=? WHERE id=?", (n["employee_id"][:20], n["cabinet_code"][:20], n["submitted_at"][:30] or None, row_id))
        hard, soft, ctx = evaluate(db, n, now, secret)
        if hard or soft:
            _review(db, row_id, hard + soft, n["cabinet_code"])
            return "needs_review"
        iid, errors = _create(db, row, n, ctx)
        if errors:
            _review(db, row_id, errors, n["cabinet_code"])
            return "needs_review"
        db.execute("UPDATE intake_rows SET status='accepted', inspection_id=?, reason='ผ่านกฎยอมรับอัตโนมัติ', decided_at=datetime('now','localtime') WHERE id=?", (iid, row_id))
        return "accepted"


def ingest(db, items: list[dict]) -> list[int]:
    """items: {external_id, source, raw:dict} → เข้าตารางพัก (ซ้ำ external_id ข้าม) คืนรหัสแถวใหม่"""
    new = []
    with txn(db):
        for it in items:
            payload = json.dumps(it["raw"], ensure_ascii=False, default=str)
            if len(payload) > MAX_PAYLOAD:
                cur = db.execute("INSERT OR IGNORE INTO intake_rows(external_id, source, payload, status, reason) VALUES(?,?,?,'rejected','ข้อมูลใหญ่เกินกำหนด')",
                                 (it["external_id"][:100], it["source"], payload[:2000]))
            else:
                cur = db.execute("INSERT OR IGNORE INTO intake_rows(external_id, source, payload) VALUES(?,?,?)", (it["external_id"][:100], it["source"], payload))
            if cur.rowcount and len(payload) <= MAX_PAYLOAD:
                new.append(cur.lastrowid)
    return new


def decide_accept(db, row_id: int, user, reason: str, secret: str) -> list[str]:
    reason = (reason or "").strip()
    if not reason or len(reason) > 300:
        return ["ต้องระบุเหตุผลที่ยอมรับ (ไม่เกิน 300 ตัวอักษร)"]
    with txn(db):
        row = db.execute("SELECT * FROM intake_rows WHERE id=? AND status='needs_review'", (row_id,)).fetchone()
        if row is None:
            return ["แถวนี้ตัดสินไปแล้วหรือไม่ต้องตัดสิน"]
        n = normalize(db, json.loads(row["payload"]))
        hard, soft, ctx = evaluate(db, n, datetime.now(), secret)
        if hard:
            return ["ยอมรับไม่ได้ เพราะข้อมูลไม่ครบ/ผิดโครงสร้าง: " + "; ".join(hard)[:200]]
        iid, errors = _create(db, row, n, ctx)
        if errors:
            return errors
        db.execute("UPDATE intake_rows SET status='accepted', inspection_id=?, reason=?, decided_by=?, decided_at=datetime('now','localtime') WHERE id=?",
                   (iid, f"เจ้าหน้าที่ยอมรับ: {reason}"[:500], user["id"], row_id))
        db.execute("UPDATE inspections SET audit_flag=1 WHERE id=?", (iid,))                # ที่ยอมรับด้วยมือ = เข้ารายการสุ่มตรวจหน้างานเสมอ
    return []


def decide_reject(db, row_id: int, user, reason: str) -> list[str]:
    reason = (reason or "").strip()
    if not reason or len(reason) > 300:
        return ["ต้องระบุเหตุผลที่ปฏิเสธ (ไม่เกิน 300 ตัวอักษร)"]
    with txn(db):
        cur = db.execute("UPDATE intake_rows SET status='rejected', reason=?, decided_by=?, decided_at=datetime('now','localtime') WHERE id=? AND status='needs_review'",
                         (f"เจ้าหน้าที่ปฏิเสธ: {reason}"[:500], user["id"], row_id))
        if cur.rowcount == 0:
            return ["แถวนี้ตัดสินไปแล้วหรือไม่ต้องตัดสิน"]
    return []


# ---------------- ไฟล์ Excel / CSV (ทางสำรอง) ----------------
MAX_FILE = 2_000_000
MAX_ROWS = 2000
MAX_COLS = 80


def _rows_from_file(filename: str, data: bytes) -> tuple[list[dict], list[str]]:
    name = (filename or "").lower()
    if len(data) > MAX_FILE:
        return [], ["ไฟล์ใหญ่เกิน 2 MB"]
    if name.endswith(".csv"):
        import csv
        try:
            text = data.decode("utf-8-sig")
        except UnicodeDecodeError:
            return [], ["ไฟล์ CSV ต้องเป็น UTF-8"]
        rows = list(csv.DictReader(io.StringIO(text)))
    elif name.endswith(".xlsx"):
        try:
            z = zipfile.ZipFile(io.BytesIO(data))
            if sum(i.file_size for i in z.infolist()) > 30_000_000:
                return [], ["ไฟล์ Excel ขยายแล้วใหญ่ผิดปกติ"]
            from openpyxl import load_workbook
            ws = load_workbook(io.BytesIO(data), read_only=True, data_only=True).worksheets[0]
            it = ws.iter_rows(values_only=True)
            head = next(it, None)
            if head is None:
                return [], ["ไฟล์ว่าง"]
            head = [str(h or "").strip() for h in head[:MAX_COLS]]
            rows = []
            for r in it:
                if len(rows) > MAX_ROWS:
                    break
                if any(c not in (None, "") for c in r):
                    rows.append({h: r[i] if i < len(r) else None for i, h in enumerate(head) if h})
        except (zipfile.BadZipFile, KeyError, ValueError, OSError, StopIteration):
            return [], ["อ่านไฟล์ Excel ไม่ได้ (ต้องเป็น .xlsx ที่ไม่เสียหาย)"]
    else:
        return [], ["รองรับเฉพาะไฟล์ .xlsx หรือ .csv"]
    if not rows:
        return [], ["ไม่พบข้อมูลในไฟล์"]
    if len(rows) > MAX_ROWS:
        return [], [f"เกิน {MAX_ROWS:,} แถวต่อไฟล์"]
    return rows, []


def import_file(db, filename: str, data: bytes, secret: str):
    rows, errors = _rows_from_file(filename, data)
    if errors:
        return {}, errors
    items = []
    for r in rows:
        r = {str(k)[:100]: (v if isinstance(v, (str, int, float, datetime, date, type(None))) else str(v)) for k, v in r.items() if k}
        ident = next((str(v) for k, v in r.items() if _k(k) in ("id", "responseid") and v not in (None, "")), "")
        canon = json.dumps(r, ensure_ascii=False, sort_keys=True, default=str)
        ext = f"excel:{ident}" if ident else "excel:" + hashlib.sha256(canon.encode()).hexdigest()[:20]
        items.append({"external_id": ext, "source": "excel", "raw": r})
    run = db.execute("INSERT INTO intake_runs(source) VALUES('excel')").lastrowid
    new = ingest(db, items)
    out = {"read": len(items), "new": len(new), "accepted": 0, "review": 0}
    for rid in new:
        res = process_row(db, rid, secret)
        out["accepted" if res == "accepted" else "review"] += 1
    db.execute("UPDATE intake_runs SET status='ok', finished_at=datetime('now','localtime'), fetched=?, new_rows=?, accepted=?, review=? WHERE id=?", (out["read"], out["new"], out["accepted"], out["review"], run))
    return out, []


# ---------------- Microsoft Graph ----------------
def pull(db, client, secret: str, now: datetime | None = None) -> dict:
    """ดึงจาก SharePoint ผ่าน Graph (delta) → ตารางพัก → ตรวจ/ยอมรับอัตโนมัติ; บันทึกผลรอบใน intake_runs"""
    from .msgraph import GraphError, GraphResync
    run = db.execute("INSERT INTO intake_runs(source) VALUES('graph')").lastrowid
    out = {"fetched": 0, "new": 0, "accepted": 0, "review": 0}
    err = ""
    try:
        link = appsettings.get(db, "m365.delta_link") or None
        try:
            items, new_link = client.delta_items(link)
        except GraphResync:
            items, new_link = client.delta_items(None)
        out["fetched"] = len(items)
        batch = []
        for it in items:
            f = it.get("fields") or {}
            raw = dict(f) if isinstance(f, dict) else {}
            raw.setdefault("created", it.get("createdDateTime", ""))
            batch.append({"external_id": f"graph:{it.get('id')}", "source": "graph", "raw": raw})
        new = ingest(db, batch)
        out["new"] = len(new)
        for rid in new:
            res = process_row(db, rid, secret, now)
            out["accepted" if res == "accepted" else "review"] += 1
        if new_link:                                                          # เก็บ deltaLink หลังบันทึกแถวครบแล้วเท่านั้น (พังกลางทางรอบหน้าอ่านซ้ำได้ ตารางพักกันซ้ำ)
            appsettings.put(db, "m365.delta_link", new_link)
        status = "ok"
    except GraphError as exc:
        status, err = "error", f"{exc.kind} {exc.status}".strip()
    except Exception as exc:  # noqa: BLE001
        status, err = "error", type(exc).__name__
    db.execute("UPDATE intake_runs SET status=?, finished_at=datetime('now','localtime'), fetched=?, new_rows=?, accepted=?, review=?, error=? WHERE id=?",
               (status, out["fetched"], out["new"], out["accepted"], out["review"], err, run))
    return {**out, "status": status, "error": err}


def pull_if_configured(db, secret: str | None = None) -> dict | None:
    from . import m365cfg
    import os
    secret = secret or os.environ.get("ENV_SECRET_KEY") or os.environ.get("SSO_SECRET", "")
    cfg = m365cfg.get(db, secret)
    if not (cfg["enabled"] and m365cfg.configured(cfg)):
        return None
    if db.execute("SELECT 1 FROM intake_runs WHERE source='graph' AND status='running' AND started_at > datetime('now','localtime','-10 minutes')").fetchone():
        return None
    return pull(db, m365cfg.build_client(db, secret), secret)
