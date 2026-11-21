"""envstore/delivery.py — ส่งคิวแจ้งเตือนออกทางอีเมล (SMTP) และ Teams (Incoming Webhook)

ตั้งค่าจากไฟล์ .env (ชื่อเดียวกับ Safety): SMTP_HOST, SMTP_PORT, SMTP_TLS(starttls|ssl|ว่าง), SMTP_USER, SMTP_PASSWORD, SMTP_FROM, TEAMS_WEBHOOK_URL
ความลับอยู่ใน .env เท่านั้น (ไม่เก็บในฐานข้อมูล ไม่เขียน log); ช่องทางที่ไม่ได้ตั้งค่า = ข้ามเงียบ ๆ (ยังเห็นในกระดิ่ง)"""
from __future__ import annotations

import json
import os
import smtplib
import ssl
import urllib.request
from email.message import EmailMessage
from urllib.parse import urlsplit

MAX_ATTEMPTS = 5
TEAMS_SUFFIXES = ("webhook.office.com", "logic.azure.com", "environment.api.powerplatform.com", "powerplatform.com")


def teams_ok(url: str) -> bool:
    try:
        p = urlsplit(url)
        host = (p.hostname or "").lower()
        return p.scheme == "https" and bool(host) and not p.username and p.port in (None, 443) and any(host == s or host.endswith("." + s) for s in TEAMS_SUFFIXES)
    except ValueError:
        return False


def _clean(text: str) -> str:
    return " ".join(str(text).replace("\r", " ").replace("\n", " ").split())


def _base_url(db, env) -> str:
    from . import appsettings
    return appsettings.get(db, "public_url") or env.get("ENVSTORE_URL", "").rstrip("/")


def _http_post(url: str, payload: dict, timeout: float = 10.0) -> None:
    req = urllib.request.Request(url, data=json.dumps(payload).encode("utf-8"), headers={"Content-Type": "application/json"}, method="POST")
    from .msgraph import _NoRedirect
    opener = urllib.request.build_opener(_NoRedirect, urllib.request.HTTPSHandler(context=ssl.create_default_context()))      # ไม่ตามการเปลี่ยนเส้นทางไปโฮสต์อื่น
    with opener.open(req, timeout=timeout) as r:                                                       # noqa: S310 — https + โดเมนที่อนุญาตตรวจแล้ว
        if r.status >= 300:
            raise RuntimeError(f"HTTP {r.status}")


def _send_mail(env, to: str, subject: str, body: str, smtp_cls=smtplib.SMTP, smtp_ssl_cls=smtplib.SMTP_SSL) -> None:
    msg = EmailMessage()
    msg["From"], msg["To"], msg["Subject"] = env.get("SMTP_FROM") or env.get("SMTP_USER", ""), _clean(to), _clean(subject)
    msg.set_content(body)
    port = int(env.get("SMTP_PORT") or 25)
    mode = (env.get("SMTP_TLS") or "").lower()
    cls = smtp_ssl_cls if mode == "ssl" else smtp_cls
    with cls(env["SMTP_HOST"], port, timeout=15) as s:
        if mode == "starttls":
            s.starttls(context=ssl.create_default_context())
        if env.get("SMTP_USER"):
            s.login(env["SMTP_USER"], env.get("SMTP_PASSWORD", ""))
        s.send_message(msg)


def deliver_pending(db, env=None, *, limit: int = 50, mail=_send_mail, post=_http_post) -> dict:
    env = os.environ if env is None else env
    stats = {"sent": 0, "failed": 0, "skipped": 0}
    base = _base_url(db, env)
    channels = [c for c, ok in (("email", bool(env.get("SMTP_HOST"))), ("teams", bool(env.get("TEAMS_WEBHOOK_URL")))) if ok]
    stats["skipped"] = db.execute("SELECT COUNT(*) FROM outbox WHERE status='pending'" + (f" AND channel NOT IN ({','.join('?' for _ in channels)})" if channels else ""), channels).fetchone()[0]
    if not channels:
        return stats
    rows = db.execute(f"SELECT * FROM outbox WHERE status='pending' AND channel IN ({','.join('?' for _ in channels)}) ORDER BY id LIMIT ?", (*channels, limit)).fetchall()
    for r in rows:
        link = (base + r["body"]) if base and r["body"].startswith("/") else r["body"]
        text = f"{r['subject']}\n{link}".strip()
        try:
            if r["channel"] == "email":
                mail(env, r["target"], _clean(f"[Environment Store] {r['subject']}"), text)
            else:
                url = env.get("TEAMS_WEBHOOK_URL", "")
                if not teams_ok(url):
                    raise ValueError("TEAMS_WEBHOOK_URL ไม่ใช่โดเมนของ Microsoft (https เท่านั้น)")
                post(url, {"text": text})
            db.execute("UPDATE outbox SET status='sent', sent_at=datetime('now','localtime'), attempts=attempts+1, last_error='' WHERE id=?", (r["id"],))
            stats["sent"] += 1
        except Exception as exc:  # noqa: BLE001 — ส่งไม่สำเร็จต้องไม่ล้มทั้งงาน; เก็บเฉพาะชนิดข้อผิดพลาด ไม่เก็บรายละเอียดที่อาจมีความลับ
            n = r["attempts"] + 1
            db.execute("UPDATE outbox SET attempts=?, last_error=?, status=? WHERE id=?", (n, type(exc).__name__, "failed" if n >= MAX_ATTEMPTS else "pending", r["id"]))
            stats["failed"] += 1
    return stats
