"""envstore/appsettings.py — ค่าตั้งที่ผู้ดูแลแก้บนเว็บ (ตาราง app_settings)"""
from __future__ import annotations

DEFAULT_HOWTO = ("วิธีเบิกของ: 1) รอแจ้งเตือน/อีเมลว่าส่วนกลางเตรียมของแล้ว 2) มารับของตามวัน-เวลาที่นัดที่สโตร์กลางแผนกสิ่งแวดล้อม "
                 "3) สแกน QR บนบิลจ่ายของและกด «ยืนยันรับของ» 4) นำของไปเติมที่ตู้ แล้วสแกน QR ที่ตู้และกด «ยืนยันเติมของแล้ว»")
DEFAULTS = {"inspection_due_day": "5", "count_due_day": "25", "issue_due_day": "10", "issue_notice_days": "2", "public_url": "", "audit_pct": "10",
            "forms_prefill_url": "", "forms_req_prefill_url": "", "forms_sand_prefill_url": "", "qr_mode": "permanent", "withdraw_howto": DEFAULT_HOWTO}


def get(db, key: str) -> str:
    row = db.execute("SELECT value FROM app_settings WHERE key=?", (key,)).fetchone()
    return row[0] if row else DEFAULTS.get(key, "")


def get_int(db, key: str, lo: int, hi: int) -> int:
    try:
        return min(hi, max(lo, int(get(db, key))))
    except ValueError:
        return int(DEFAULTS[key])


def put(db, key: str, value: str) -> None:
    db.execute("INSERT INTO app_settings(key, value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value", (key, value))


def validate_and_save(db, form) -> list[str]:
    from .ledger import ascii_int, txn
    errors, clean = [], {}
    for key, lo, hi, label in (("inspection_due_day", 1, 28, "วันสุดท้ายของรอบตรวจ"), ("count_due_day", 1, 28, "วันที่เริ่มเตือนนับสต็อก"),
                               ("issue_due_day", 1, 28, "วันสุดท้ายของการตัดจ่ายของ")):
        if key == "issue_due_day" and key not in form:
            continue
        n = ascii_int(form.get(key, ""), 2)
        if n is None or not lo <= n <= hi:
            errors.append(f"{label} ต้องเป็นเลข {lo}-{hi}")
        else:
            clean[key] = str(n)
    if "issue_notice_days" in form:
        n = ascii_int(form.get("issue_notice_days", ""), 2)
        if n is None or not 0 <= n <= 14:
            errors.append("จำนวนวันแจ้งล่วงหน้าก่อนตัดจ่ายต้องเป็นเลข 0-14")
        else:
            clean["issue_notice_days"] = str(n)
    if "withdraw_howto" in form:
        t = (form.get("withdraw_howto") or "").strip()
        if len(t) > 800:
            errors.append("ข้อความวิธีเบิกของยาวเกิน 800 ตัวอักษร")
        clean["withdraw_howto"] = t or DEFAULT_HOWTO
    if "audit_pct" in form:
        n = ascii_int(form.get("audit_pct", ""), 3)
        if n is None or n > 100:
            errors.append("สัดส่วนสุ่มตรวจหน้างานต้องเป็นเลข 0-100 (%)")
        else:
            clean["audit_pct"] = str(n)
    for key, needs in (("forms_prefill_url", ("{CAB}", "{TOKEN}")), ("forms_req_prefill_url", ("{REQ}", "{TOKEN}")), ("forms_sand_prefill_url", ("{CAB}", "{TOKEN}"))):
        if key in form:
            fu = (form.get(key) or "").strip()
            if fu:
                from urllib.parse import urlsplit
                try:
                    host = (urlsplit(fu).hostname or "").lower()
                except ValueError:
                    host = ""
                if not (fu.startswith("https://") and host in ("forms.office.com", "forms.microsoft.com", "forms.cloud.microsoft") and all(k in fu for k in needs)
                        and len(fu) <= 800 and not any(c in fu for c in " \t\r\n\"'<>")):
                    errors.append(f"ลิงก์ Forms ต้องเป็น https ของ forms.office.com / forms.microsoft.com และมี {' กับ '.join(needs)} ในตำแหน่งค่าที่เติมล่วงหน้า")
            clean[key] = fu
    if "qr_mode" in form:
        m = (form.get("qr_mode") or "").strip()
        if m not in ("permanent", "monthly"):
            errors.append("รูปแบบรหัส QR ต้องเป็น ถาวร หรือ รายเดือน")
        else:
            clean["qr_mode"] = m
    url = (form.get("public_url") or "").strip()
    if url and (not url.lower().startswith(("http://", "https://")) or len(url) > 200 or any(c in url for c in " \t\r\n\"'<>")):
        errors.append("ที่อยู่เว็บสำหรับ QR ต้องขึ้นต้นด้วย http:// หรือ https:// และห้ามมีช่องว่าง")
    clean["public_url"] = url.rstrip("/")
    if errors:
        return errors
    with txn(db):
        for k, v in clean.items():
            put(db, k, v)
    return []
