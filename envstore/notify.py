"""envstore/notify.py — แจ้งเตือนในระบบ (กระดิ่ง) — ซ้ำไม่ได้เพราะมี dedupe_key"""
from __future__ import annotations


def push(db, user_ids, title: str, link: str, dedupe_key: str, teams: bool = False) -> int:
    """แจ้งในระบบ + (ถ้าผู้ใช้มีอีเมล) เข้าคิวส่งอีเมล; teams=True = เข้าคิวโพสต์ช่อง Teams ของส่วนกลางหนึ่งครั้งต่อเหตุการณ์"""
    n = 0
    for uid in set(user_ids):
        cur = db.execute("INSERT OR IGNORE INTO notifications(user_id, title, link, dedupe_key) VALUES(?,?,?,?)",
                         (uid, title[:200], link[:200], f"{dedupe_key}|{uid}"))
        n += cur.rowcount
        if cur.rowcount:
            row = db.execute("SELECT email FROM users WHERE id=?", (uid,)).fetchone()
            if row and row[0]:
                db.execute("INSERT OR IGNORE INTO outbox(channel, target, dedupe_key, subject, body) VALUES('email',?,?,?,?)", (row[0], dedupe_key, title[:200], link[:200]))
    if teams and n:
        db.execute("INSERT OR IGNORE INTO outbox(channel, target, dedupe_key, subject, body) VALUES('teams','',?,?,?)", (dedupe_key, title[:200], link[:200]))
    return n


def unread_count(db, user_id: int) -> int:
    return db.execute("SELECT COUNT(*) FROM notifications WHERE user_id=? AND read_at IS NULL", (user_id,)).fetchone()[0]


def roles(db, *names):
    q = ",".join("?" for _ in names)
    return [r[0] for r in db.execute(f"SELECT id FROM users WHERE active=1 AND role IN ({q})", names)]


def unit_users(db, unit: str, *names):
    if not (unit or "").strip():
        return []
    q = ",".join("?" for _ in names)
    return [r[0] for r in db.execute(f"SELECT id FROM users WHERE active=1 AND unit=? AND role IN ({q})", (unit, *names))]


def email_only(db, email: str, title: str, link: str, dedupe_key: str) -> int:
    """ส่งอีเมลอย่างเดียวให้ผู้ที่ไม่มีบัญชีในระบบ (เช่น ผู้ตรวจในทะเบียนที่กรอก Forms) — ซ้ำไม่ได้เพราะมี dedupe_key"""
    email = (email or "").strip()
    if not email:
        return 0
    cur = db.execute("INSERT OR IGNORE INTO outbox(channel, target, dedupe_key, subject, body) VALUES('email',?,?,?,?)", (email[:200], dedupe_key, title[:200], link[:200]))
    return cur.rowcount
