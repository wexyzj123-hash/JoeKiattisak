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
    "name": {"fullname", "name", "ชื่อ-นามสกุล", "ชื่อนามสกุล"},                     # ไม่รวม «ชื่อ» เฉยๆ เพราะเป็นหัวคอลัมน์ Title ของรายการ SharePoint ภาษาไทย
    "cabinet_code": {"cabinetcode", "cabinet", "ตู้ที่ตรวจ", "ตู้", "รหัสตู้"},
    "qr_token": {"qrtoken", "token", "รหัสยืนยันจากqr", "รหัสยืนยัน", "รหัสยืนยันจากqrกรอกให้อัตโนมัติ"},
    "note": {"note", "หมายเหตุ", "หมายเหตุปัญหาที่พบ"},
    "checks": {"checks", "องค์ประกอบ", "องค์ประกอบมาตรฐาน", "ข้อที่เรียบร้อย"},
    "submitted_at": {"submittedat", "completiontime", "เวลาที่เสร็จสมบูรณ์", "เวลาเสร็จสมบูรณ์", "created", "createdat", "สร้างเมื่อ", "เวลาส่ง", "เวลาที่ส่ง"},
    "response_id": {"responseid", "รหัสคำตอบ"},
    "req_no": {"เลขที่ใบเบิก", "เลขใบเบิก", "reqno", "requisitionno"},
    "req_token": {"รหัสยืนยันใบเบิก", "รหัสใบเบิก", "reqtoken"},
    "action": {"การดำเนินการ", "ดำเนินการ", "action"},
}


def _k(text) -> str:
    return re.sub(r"[\s_()（）:]+", "", str(text or "").strip().lower())


def _clip(v) -> str:
    if v is None:
        return ""
    if isinstance(v, bool):
        return str(v)
    if isinstance(v, float) and v.is_integer():
        return str(int(v))                                  # Excel/JSON ส่งเลขเต็มมาเป็น 3.0
    if isinstance(v, (list, tuple)):
        return ";".join(str(x).strip() for x in v)[:MAX_FIELD]   # ตัวเลือกหลายข้อจาก SharePoint
    if isinstance(v, (datetime, date)):
        return v.isoformat(sep=" ") if isinstance(v, datetime) else v.isoformat()
    return str(v).strip()[:MAX_FIELD]


def _short(name: str) -> str:
    return re.split(r"[\s(]", name.strip(), maxsplit=1)[0]


def normalize(db, raw: dict) -> dict:
    """คอลัมน์/ฟิลด์ที่ได้มา (ชื่อภาษาอังกฤษหรือไทย) → โครงมาตรฐาน; ค่าทั้งหมดยังเป็นข้อความดิบ (ตรวจชนิดทีหลัง)"""
    n = {"employee_id": "", "name": "", "cabinet_code": "", "qr_token": "", "note": "", "checks": "", "submitted_at": "", "response_id": "", "req_no": "", "req_token": "", "action": "", "counts": {}, "conditions": {}}
    its = db.execute("SELECT id, code, name_th FROM items").fetchall()
    by_code = {_k(i["code"]).replace("-", ""): i["id"] for i in its}
    by_short = {_k(_short(i["name_th"])): i["id"] for i in its}
    for key, val in raw.items():
        kk, v = _k(key), _clip(val)
        field = next((f for f, al in ALIASES.items() if kk in al), None)
        if field:
            if not v and n.get(field):
                continue                                                      # คอลัมน์ซ้ำความหมายที่ว่างไม่ทับค่าที่มีอยู่แล้ว
            n[field] = v
            if field == "employee_id" and v:                                  # ตัวเลือก «รหัส — ชื่อ» จาก Forms: เอาเฉพาะรหัส, ชื่อเติมให้ถ้ายังว่าง
                code, _, rest = v.replace("—", " ").replace(" - ", " ").partition(" ")
                n["employee_id"] = code.strip()
                if rest.strip() and not n["name"]:
                    n["name"] = rest.strip(" -—")[:MAX_FIELD]
            continue
        m = re.fullmatch(r"(cnt|cond)(eq\d+)", kk)
        if m and m.group(2) in by_code:
            (n["counts"] if m.group(1) == "cnt" else n["conditions"])[by_code[m.group(2)]] = v
            continue
        if kk.startswith("สภาพ"):
            for s, iid in by_short.items():
                if s and kk[len("สภาพ"):].startswith(s):
                    n["conditions"][iid] = v
                    break
            continue
        for s, iid in by_short.items():
            if s and kk.startswith(s):
                n["counts"][iid] = v
                break
    return n


def _parse_dt(text: str):
    """เวลาที่ระบุเขตเวลา (Z / +00:00 จาก SharePoint) แปลงเป็นเวลาท้องถิ่นของเซิร์ฟเวอร์; ไม่ระบุเขตเวลา (Excel) ถือเป็นเวลาท้องถิ่นอยู่แล้ว"""
    text = (text or "").strip()
    if text.endswith(("Z", "z")):
        text = text[:-1] + "+00:00"
    for f in (None, "%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%d/%m/%Y %H:%M:%S", "%d/%m/%Y %H:%M", "%d/%m/%Y"):
        try:
            dt = datetime.fromisoformat(text) if f is None else datetime.strptime(text, f)
        except ValueError:
            continue
        return dt.astimezone().replace(tzinfo=None) if dt.tzinfo is not None else dt
    return None


def _checks_keys(text: str) -> list[str]:
    text = text or ""
    parts = None
    if text.lstrip().startswith("["):                       # Power Automate ส่งตัวเลือกหลายข้อเป็นอาร์เรย์ JSON: ["ข้อ 1","ข้อ 2"]
        try:
            val = json.loads(text)
            if isinstance(val, list):
                parts = [str(x).strip() for x in val if str(x).strip()]
        except ValueError:
            parts = None
    if parts is None:
        parts = [p.strip() for p in re.split(r"[;,\n]", text) if p.strip()]
    out = []
    labels = {}
    for key, label in inspections.CHECKS + inspections.SAND_CHECKS:
        labels.setdefault(key, set()).update({key, label})
    for key, names in labels.items():
        if any(p in names for p in parts):
            out.append(key)
    return out


def evaluate(db, n: dict, now: datetime, secret: str, external_id: str = ""):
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
    ctx.update(cab=cab, sub=sub, external_id=external_id)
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
    if not cabinets.token_valid(db, secret, cab, n["qr_token"], sub.date()):
        soft.append("รหัสยืนยัน QR/รหัสตู้ไม่ถูกต้องหรือหมดอายุ")
    if cabinets.period_of(sub.date()) not in (cabinets.period_of(now.date()), cabinets.prev_period(now.date())):
        soft.append("เวลาส่งอยู่นอกงวดตรวจปัจจุบัน")
    emp = n["employee_id"][:20]
    lo, hi = (sub - timedelta(minutes=FLOOD_MINUTES)).strftime("%Y-%m-%d %H:%M:%S"), sub.strftime("%Y-%m-%d %H:%M:%S")
    if emp and db.execute("SELECT COUNT(*) FROM intake_rows WHERE employee_id=? AND submitted_at>=? AND submitted_at<=? AND external_id<>?", (emp, lo, hi, ctx.get("external_id", ""))).fetchone()[0] >= FLOOD_LIMIT:
        soft.append("ส่งถี่ผิดปกติจากรหัสพนักงานเดียวกัน")                  # นับตามเวลาที่ส่งจริง ไม่ใช่เวลาที่ดึง — แบ็กล็อก/นำเข้าไฟล์ไม่ถูกจับผิด
    if db.execute("SELECT 1 FROM inspections WHERE cabinet_id=? AND period=? AND status='confirmed'", (cab["id"], cabinets.period_of(sub.date()))).fetchone():
        soft.append("งวดนี้ SV ยืนยันผลตรวจของตู้นี้ไปแล้ว")
    elif db.execute("SELECT 1 FROM inspections WHERE cabinet_id=? AND period=? AND status='submitted'", (cab["id"], cabinets.period_of(sub.date()))).fetchone():
        soft.append("ซ้ำงวด: ตู้นี้มีผลตรวจที่รอ SV ยืนยันอยู่แล้ว (ยอมรับด้วยมือเพื่อแทนที่ได้)")
    return hard, soft, ctx


def evaluate_req(db, n: dict, secret: str):
    """แถวจากฟอร์มที่ 2 (ยืนยันรับของ / เติมของที่ตู้): คืน (hard, soft, ctx) — soft = ไม่ผ่านกฎความน่าเชื่อถือ ต้องให้เจ้าหน้าที่ตัดสิน"""
    from . import requisitions
    hard, soft, ctx = [], [], {}
    row = db.execute("SELECT id FROM requisitions WHERE upper(number)=upper(?)", (n["req_no"].strip(),)).fetchone()
    if row is None:
        hard.append("ไม่พบใบเบิกตามเลขที่กรอก")
        return hard, soft, ctx
    r = requisitions.get(db, row[0])
    act = n["action"].strip()
    action = "refill" if "เติม" in act else ("receive" if "รับ" in act else None)
    if action is None:
        hard.append("การดำเนินการต้องเป็น «รับของแล้ว» หรือ «เติมของที่ตู้แล้ว»")
    ctx.update(r=r, action=action)
    if not requisitions.slip_ok(secret, r, n["req_token"]):
        soft.append("รหัสยืนยันใบเบิกไม่ถูกต้อง")
    ins = inspectors.find(db, n["employee_id"])
    if ins is None or not ins["active"]:
        soft.append("รหัสพนักงานไม่อยู่ในทะเบียนผู้มีสิทธิ์ตรวจ")
    elif ins["unit"] and ins["unit"].strip() != (r["cab_unit"] or "").strip():
        soft.append("ผู้ยืนยันไม่ได้อยู่ในหน่วยงานของตู้นี้")
    ctx["inspector"] = ins
    if action == "receive":
        if r["status"] != "issued":
            soft.append("ใบเบิกยังไม่ได้เตรียมของหรือปิดไปแล้ว")
        elif r["received_at"]:
            soft.append("ใบเบิกนี้ยืนยันรับของไปแล้ว")
    elif action == "refill" and r["status"] not in ("open", "issued"):
        soft.append("ใบเบิกนี้ปิดหรือยืนยันเติมของไปแล้ว")
    return hard, soft, ctx


def _apply_req(db, ctx: dict, n: dict) -> list[str]:
    from . import requisitions
    ins = ctx.get("inspector")
    name = (ins["name"] if ins else "") or n["name"] or n["employee_id"]
    if ctx["action"] == "receive":
        return requisitions.receive_external(db, ctx["r"]["id"], n["employee_id"], name)
    return requisitions.confirm_external(db, ctx["r"]["id"], n["employee_id"], name)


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
        if n["req_no"]:                                           # ฟอร์มที่ 2: ยืนยันรับของ/เติมของ ตามใบเบิก
            hard, soft, rctx = evaluate_req(db, n, secret)
            r = rctx.get("r")
            db.execute("UPDATE intake_rows SET employee_id=?, cabinet_code=?, requisition_id=?, submitted_at=? WHERE id=?",
                       (n["employee_id"][:20], (r["code"] if r else n["req_no"])[:20], r["id"] if r else None, (_parse_dt(n["submitted_at"]) or now).strftime("%Y-%m-%d %H:%M:%S"), row_id))
            if hard or soft:
                _review(db, row_id, hard + soft, "")
                return "needs_review"
            errors = _apply_req(db, rctx, n)
            if errors:
                _review(db, row_id, errors, "")
                return "needs_review"
            db.execute("UPDATE intake_rows SET status='accepted', reason='ผ่านกฎยอมรับอัตโนมัติ (ใบเบิก)', decided_at=datetime('now','localtime') WHERE id=?", (row_id,))
            return "accepted"
        hard, soft, ctx = evaluate(db, n, now, secret, row["external_id"])
        norm_sub = ctx["sub"].strftime("%Y-%m-%d %H:%M:%S") if "sub" in ctx else None
        db.execute("UPDATE intake_rows SET employee_id=?, cabinet_code=?, submitted_at=? WHERE id=?", (n["employee_id"][:20], n["cabinet_code"][:20], norm_sub, row_id))
        if hard or soft:
            _review(db, row_id, hard + soft, n["cabinet_code"])
            return "needs_review"
        iid, errors = _create(db, row, n, ctx)
        if errors:
            _review(db, row_id, errors, n["cabinet_code"])
            return "needs_review"
        db.execute("UPDATE intake_rows SET status='accepted', inspection_id=?, reason='ผ่านกฎยอมรับอัตโนมัติ', decided_at=datetime('now','localtime') WHERE id=?", (iid, row_id))
        return "accepted"


def process_pending(db, secret: str, now: datetime | None = None) -> dict:
    """ประมวลผลทุกแถวที่ยัง pending (รวมที่ค้างจากรอบก่อน); แถวที่ประมวลผลพังย้ายไป needs_review — ไม่ค้างเงียบ"""
    out = {"accepted": 0, "review": 0}
    for (rid,) in db.execute("SELECT id FROM intake_rows WHERE status='pending' ORDER BY id").fetchall():
        try:
            res = process_row(db, rid, secret, now)
        except Exception as exc:  # noqa: BLE001
            with txn(db):
                db.execute("UPDATE intake_rows SET status='needs_review', reason=? WHERE id=? AND status='pending'", (f"ประมวลผลไม่สำเร็จ ({type(exc).__name__})", rid))
            res = "needs_review"
        out["accepted" if res == "accepted" else "review"] += 1
    return out


def _notify_summary(db, run_id: int, review: int, source: str) -> None:
    if review:
        notify.push(db, notify.roles(db, "storekeeper", "admin"), f"ผลตรวจจาก Forms/{source} ค้างรอตัดสิน {review} แถว", "/intake", f"intake-review-run-{run_id}", teams=True)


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
        if n["req_no"]:
            hard, soft, rctx = evaluate_req(db, n, secret)
            if hard:
                return ["ยอมรับไม่ได้ เพราะข้อมูลไม่ครบ/ผิดโครงสร้าง: " + "; ".join(hard)[:200]]
            errors = _apply_req(db, rctx, n)
            if errors:
                return errors
            db.execute("UPDATE intake_rows SET status='accepted', reason=?, decided_by=?, decided_at=datetime('now','localtime') WHERE id=?", (f"เจ้าหน้าที่ยอมรับ: {reason}"[:500], user["id"], row_id))
            return []
        hard, soft, ctx = evaluate(db, n, datetime.now(), secret, row["external_id"])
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
        try:
            rows = []
            for r in csv.DictReader(io.StringIO(text)):
                if len(rows) > MAX_ROWS:
                    break
                if len(r) > MAX_COLS:
                    return [], [f"เกิน {MAX_COLS} คอลัมน์"]
                rows.append(r)
        except (csv.Error, ValueError):
            return [], ["อ่านไฟล์ CSV ไม่ได้ (รูปแบบไม่ถูกต้อง)"]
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
        except Exception:  # noqa: BLE001 — ไฟล์ Excel เสีย/โครงสร้างผิดทุกชนิด = แจ้งผู้ใช้ ไม่ใช่ 500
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
        rid = next((_clip(v) for k, v in r.items() if _k(k) in ALIASES["response_id"] and v not in (None, "")), "")
        canon = json.dumps(r, ensure_ascii=False, sort_keys=True, default=str)
        ext = f"resp:{rid[:60]}" if rid else "excel:" + hashlib.sha256(canon.encode()).hexdigest()[:20]       # ไม่ใช้ «Id» ของ Forms (เริ่มใหม่ต่อฟอร์ม ชนกันได้)
        items.append({"external_id": ext, "source": "excel", "raw": r})
    run = db.execute("INSERT INTO intake_runs(source) VALUES('excel')").lastrowid
    new = ingest(db, items)
    out = {"read": len(items), "new": len(new), "accepted": 0, "review": 0}
    out.update(process_pending(db, secret))
    _notify_summary(db, run, out["review"], "ไฟล์")
    db.execute("UPDATE intake_runs SET status='ok', finished_at=datetime('now','localtime'), fetched=?, new_rows=?, accepted=?, review=? WHERE id=?", (out["read"], out["new"], out["accepted"], out["review"], run))
    return out, []


# ---------------- Microsoft Graph ----------------
STABLE_SECONDS = 30                                         # ไฟล์ที่เพิ่งถูกแก้ไม่ถึงเท่านี้ = OneDrive/Forms ยังเขียนอยู่ ข้ามไปรอบหน้า
MAX_FOLDER_FILES = 20


def import_folder(db, folder: str, secret: str, now: float | None = None) -> dict | None:
    """นำเข้าไฟล์ .xlsx/.csv ในโฟลเดอร์ (เช่นโฟลเดอร์ที่ OneDrive ซิงก์ไฟล์คำตอบ Forms มาไว้) — ไม่ลงไปโฟลเดอร์ย่อย, ข้ามไฟล์ชั่วคราว/ซ่อน/ยังเขียนไม่เสร็จ/ไม่เปลี่ยนจากรอบก่อน
    แถวซ้ำถูกกันด้วยรหัสแถว (ResponseId หรือแฮช) เหมือนการอัปโหลดมือ"""
    import os
    import time
    folder = (folder or "").strip()
    if not folder:
        return None
    out = {"files": 0, "new": 0, "accepted": 0, "review": 0, "errors": []}
    if not os.path.isdir(folder):
        out["errors"].append("ไม่พบโฟลเดอร์นำเข้า")
        return out
    now = time.time() if now is None else now
    try:
        seen = json.loads(appsettings.get(db, "intake_folder_seen") or "{}")
    except ValueError:
        seen = {}
    try:
        names = sorted(n for n in os.listdir(folder) if n.lower().endswith((".xlsx", ".csv")) and not n.startswith(("~$", ".")))
    except OSError:
        out["errors"].append("อ่านโฟลเดอร์นำเข้าไม่ได้")
        return out
    for name in names[:MAX_FOLDER_FILES]:
        path = os.path.join(folder, name)
        try:
            st = os.stat(path)
        except OSError:
            continue
        if not os.path.isfile(path) or os.path.islink(path) or now - st.st_mtime < STABLE_SECONDS:
            continue
        sig = f"{st.st_size}:{int(st.st_mtime)}"
        if seen.get(name) == sig:
            continue
        seen[name] = sig                                        # ไฟล์เสีย/ใหญ่เกินก็จดไว้ ไม่อ่านซ้ำทุกรอบจนกว่าจะถูกแก้
        if st.st_size > MAX_FILE:
            out["errors"].append(f"{name}: ไฟล์ใหญ่เกิน 2 MB")
            continue
        try:
            with open(path, "rb") as fh:
                data = fh.read(MAX_FILE + 1)
        except OSError:
            seen.pop(name, None)                                # อ่านไม่ได้ชั่วคราว (ถูกล็อก) → ลองใหม่รอบหน้า
            continue
        res, errors = import_file(db, name, data, secret)
        if errors == ["ไม่พบข้อมูลในไฟล์"]:                      # ไฟล์ปลายทางของ Flow ที่ยังไม่มีคำตอบ — ไม่ใช่ข้อผิดพลาด
            continue
        if errors:
            out["errors"].append(f"{name}: {'; '.join(errors)}")
            continue
        out["files"] += 1
        for k in ("new", "accepted", "review"):
            out[k] += res.get(k, 0)
    appsettings.put(db, "intake_folder_seen", json.dumps({k: v for k, v in seen.items() if k in names}))
    return out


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
        try:                                                                  # รายการที่นำเข้าจาก CSV มีชื่อภายใน field_N → แปลงเป็นชื่อที่แสดง (EmployeeId ฯลฯ)
            names = client.column_names()
        except Exception:  # noqa: BLE001 — อ่านรายชื่อคอลัมน์ไม่ได้ก็ใช้ชื่อภายในตามเดิม
            names = {}
        batch = []
        for it in items:
            f = it.get("fields") or {}
            raw = dict(f) if isinstance(f, dict) else {}
            for internal, shown in names.items():
                if internal in raw and shown not in raw:
                    raw[shown] = raw[internal]
            raw.setdefault("created", it.get("createdDateTime", ""))
            rid_resp = next((_clip(v) for k, v in raw.items() if _k(k) in ALIASES["response_id"] and v not in (None, "")), "")
            batch.append({"external_id": f"resp:{rid_resp[:60]}" if rid_resp else f"graph:{it.get('id')}", "source": "graph", "raw": raw})
        new = ingest(db, batch)
        out["new"] = len(new)
        out.update(process_pending(db, secret, now))
        _notify_summary(db, run, out["review"], "Microsoft 365")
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
    if not secret:
        return None
    cfg = m365cfg.get(db, secret)
    if not (cfg["enabled"] and m365cfg.configured(cfg)):
        return None
    if db.execute("SELECT 1 FROM intake_runs WHERE source='graph' AND status='running' AND started_at > datetime('now','localtime','-10 minutes')").fetchone():
        return None
    return pull(db, m365cfg.build_client(db, secret), secret)
