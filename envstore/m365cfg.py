"""envstore/m365cfg.py — ตั้งค่าการเชื่อม Microsoft 365 บนหน้าเว็บ (ความลับเขียนอย่างเดียว เข้ารหัส ไม่แสดงกลับ)"""
from __future__ import annotations

import re

from shared import secretbox

from . import appsettings

PURPOSE = "envstore-m365"
FIELDS = ("tenant_id", "client_id", "site_id", "list_id")
TENANT_RE = re.compile(r"^[A-Za-z0-9.-]{3,100}$")
GUID_RE = re.compile(r"^[0-9a-fA-F-]{36}$")
SITE_RE = re.compile(r"^[A-Za-z0-9.,-]{3,300}$")
SITE_PATH_RE = re.compile(r"^[A-Za-z0-9.-]{3,100}:/sites/[A-Za-z0-9._-]{1,100}:?$")           # รูปแบบ host:/sites/ชื่อไซต์ (Graph รับแทน Site ID แบบ 3 ส่วน)


def _k(name): return f"m365.{name}"


def get(db, secret_key: str) -> dict:
    cfg = {f: appsettings.get(db, _k(f)) for f in FIELDS}
    cfg["client_secret"] = secretbox.decrypt(appsettings.get(db, _k("client_secret")), secret_key, PURPOSE)
    cfg["enabled"] = appsettings.get(db, _k("enabled")) == "1"
    return cfg


def configured(cfg: dict) -> bool:
    return all(cfg.get(f) for f in (*FIELDS, "client_secret"))


def view(db, secret_key: str) -> dict:
    """ค่าสำหรับแสดงในฟอร์ม: ความลับแสดงเพียงว่าตั้งแล้วหรือยัง"""
    cfg = get(db, secret_key)
    return {**{f: cfg[f] for f in FIELDS}, "secret_set": bool(cfg["client_secret"]), "enabled": cfg["enabled"], "configured": configured(cfg)}


def save(db, form, secret_key: str) -> list[str]:
    from .ledger import txn
    g = lambda k: (form.get(k) or "").strip()
    errors = []
    if g("tenant_id") and not TENANT_RE.match(g("tenant_id")):
        errors.append("Tenant ID ไม่ถูกต้อง")
    if g("client_id") and not GUID_RE.match(g("client_id")):
        errors.append("Client ID ต้องเป็น GUID")
    if g("site_id") and not (SITE_RE.match(g("site_id")) or SITE_PATH_RE.match(g("site_id"))):
        errors.append("Site ID ไม่ถูกต้อง")
    if g("list_id") and not GUID_RE.match(g("list_id")):
        errors.append("List ID ต้องเป็น GUID")
    secret = form.get("client_secret") or ""
    if secret and (len(secret) > 300 or re.search(r"[\x00-\x1f\s]", secret)):
        errors.append("Client Secret ไม่ถูกต้อง")
    if errors:
        return errors
    with txn(db):
        changed = any(appsettings.get(db, _k(f)) != g(f) for f in ("tenant_id", "site_id", "list_id", "client_id"))
        for f in FIELDS:
            appsettings.put(db, _k(f), g(f))
        if form.get("clear_secret"):
            appsettings.put(db, _k("client_secret"), "")
        elif secret:
            appsettings.put(db, _k("client_secret"), secretbox.encrypt(secret, secret_key, PURPOSE))
        appsettings.put(db, _k("enabled"), "1" if form.get("enabled") else "0")
        if changed:
            appsettings.put(db, _k("delta_link"), "")                  # เปลี่ยนไซต์/รายการ/แอป = เริ่มอ่านใหม่ทั้งหมด
    return []


def build_client(db, secret_key: str, **kw):
    from .msgraph import GraphClient
    c = get(db, secret_key)
    return GraphClient(c["tenant_id"], c["client_id"], c["client_secret"], c["site_id"], c["list_id"], **kw)
