"""shared/secretbox.py — เข้ารหัสความลับที่เก็บในฐานข้อมูล (เขียนอย่างเดียว ไม่แสดงกลับ)

HMAC-SHA256 แบบ CTR + แท็กตรวจความถูกต้อง (encrypt-then-MAC) คีย์มาจาก SECRET_KEY ของแอป — ไม่ต้องติดตั้งไลบรารีเพิ่ม
(รูปแบบเดียวกับ safety/channel_config.py แต่แยกเป็นโมดูลกลางให้ระบบใหม่ใช้ร่วม)"""
from __future__ import annotations

import base64
import hashlib
import hmac
import secrets

PREFIX = "enc1:"


def _keys(secret_key: str, purpose: str) -> tuple[bytes, bytes]:
    k = hashlib.sha256((purpose + ":" + str(secret_key)).encode()).digest()
    return hmac.new(k, b"enc", "sha256").digest(), hmac.new(k, b"mac", "sha256").digest()


def encrypt(plain: str, secret_key: str, purpose: str) -> str:
    ek, mk = _keys(secret_key, purpose)
    nonce = secrets.token_bytes(16)
    data = plain.encode("utf-8")
    stream = b"".join(hmac.new(ek, nonce + i.to_bytes(4, "big"), "sha256").digest() for i in range((len(data) + 31) // 32))
    ct = bytes(a ^ b for a, b in zip(data, stream))
    tag = hmac.new(mk, nonce + ct, "sha256").digest()
    return PREFIX + base64.urlsafe_b64encode(nonce + ct + tag).decode()


def decrypt(blob: str, secret_key: str, purpose: str) -> str:
    """คืนข้อความเดิม; ถูกแก้/คีย์เปลี่ยน/รูปแบบผิด → สตริงว่าง (ถือว่ายังไม่ได้ตั้งค่า) ไม่ throw"""
    if not blob or not blob.startswith(PREFIX):
        return ""
    try:
        raw = base64.urlsafe_b64decode(blob[len(PREFIX):].encode())
        nonce, ct, tag = raw[:16], raw[16:-32], raw[-32:]
        ek, mk = _keys(secret_key, purpose)
        if not hmac.compare_digest(tag, hmac.new(mk, nonce + ct, "sha256").digest()):
            return ""
        stream = b"".join(hmac.new(ek, nonce + i.to_bytes(4, "big"), "sha256").digest() for i in range((len(ct) + 31) // 32))
        return bytes(a ^ b for a, b in zip(ct, stream)).decode("utf-8")
    except (ValueError, UnicodeDecodeError):
        return ""
