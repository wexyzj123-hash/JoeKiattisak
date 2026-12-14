"""shared/timezone.py — โซนเวลาของระบบ: เวลาไทยเป็นค่าเริ่มต้นแม้เครื่องเซิร์ฟเวอร์ตั้งเป็น UTC"""
from __future__ import annotations

import os
import time
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

DEFAULT_TZ = "Asia/Bangkok"


def apply_timezone() -> str:
    """ตั้งโซนเวลาของโปรเซสทั้งหมด (datetime.now, SQLite 'localtime', log) เป็นเวลาไทย (หรือ SAFETY_TIMEZONE) ไม่ว่าเครื่องจะตั้งเป็น UTC
    ชื่อโซนที่ไม่รู้จักถอยกลับเป็น Asia/Bangkok; คืนชื่อโซนที่ใช้จริง"""
    name = (os.environ.get("SAFETY_TIMEZONE") or DEFAULT_TZ).strip()
    try:
        ZoneInfo(name)
    except (ZoneInfoNotFoundError, ValueError, OSError):
        name = DEFAULT_TZ
    if hasattr(time, "tzset"):
        os.environ["TZ"] = name
        time.tzset()
    else:                                           # Windows: runtime C อ่าน TZ เป็นรูปแบบ POSIX (เช่น ICT-7) — ชื่อ IANA อย่าง Asia/Bangkok จะถูกตีเป็น UTC
        os.environ["TZ"] = posix_tz(name)
    return name


def posix_tz(name: str) -> str:
    """แปลงชื่อโซน IANA เป็นรูปแบบ TZ ที่ runtime ของ Windows เข้าใจ (ไม่รวมเวลาออมแสง) เช่น Asia/Bangkok → ICT-7"""
    from datetime import datetime
    off = ZoneInfo(name).utcoffset(datetime.now())
    secs = int(off.total_seconds()) if off is not None else 0
    sign, secs = ("-" if secs >= 0 else "+"), abs(secs)         # รูปแบบ POSIX กลับเครื่องหมาย: UTC+7 เขียนเป็น -7
    h, m = divmod(secs // 60, 60)
    return f"ICT{sign}{h}" + (f":{m:02d}" if m else "")
