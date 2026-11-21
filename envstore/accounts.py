"""envstore/accounts.py — บัญชีผู้ใช้ของ Environment Store (ชื่อผู้ใช้ + รหัสผ่าน)"""
from __future__ import annotations

import re

from shared.auth import MIN_PASSWORD, hash_password

from .perms import ROLES

EMAIL_RE = re.compile(r"^[^@\s<>\"']{1,64}@[A-Za-z0-9.-]{1,190}\.[A-Za-z]{2,}$")
USERNAME_RE = re.compile(r"^[A-Za-z0-9._-]{3,32}$")


def admin_exists(db) -> bool:
    return db.execute("SELECT 1 FROM users WHERE role='admin' AND active=1 AND password_hash <> '' LIMIT 1").fetchone() is not None


def valid_email(value: str) -> bool:
    return not value or bool(EMAIL_RE.match(value.strip()))


def validate_new(db, username: str, name: str, password: str, role: str) -> list[str]:
    errors = []
    if not USERNAME_RE.match(username or ""):
        errors.append("ชื่อผู้ใช้ต้องเป็นตัวอักษรอังกฤษ ตัวเลข . _ - ยาว 3-32 ตัวอักษร")
    elif db.execute("SELECT 1 FROM users WHERE lower(username)=lower(?)", (username,)).fetchone():
        errors.append("ชื่อผู้ใช้นี้ถูกใช้แล้ว")
    if not (name or "").strip() or len(name.strip()) > 100:
        errors.append("กรุณากรอกชื่อ-นามสกุล (ไม่เกิน 100 ตัวอักษร)")
    if len(password or "") < MIN_PASSWORD:
        errors.append(f"รหัสผ่านต้องยาวอย่างน้อย {MIN_PASSWORD} ตัวอักษร")
    if role not in ROLES:
        errors.append("ประเภทผู้ใช้ไม่ถูกต้อง")
    return errors


def create_user(db, *, username: str, name: str, password: str, role: str, unit: str = "", email: str = "") -> int:
    cur = db.execute("INSERT INTO users(username, name, role, password_hash, unit, email) VALUES(?,?,?,?,?,?)",
                     (username, name.strip(), role, hash_password(password), (unit or "").strip()[:100], (email or "").strip()[:200]))
    return cur.lastrowid
