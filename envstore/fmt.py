"""envstore/fmt.py — แสดงวันที่เป็น พ.ศ. (เก็บเป็น ค.ศ. ISO)"""
from __future__ import annotations

from datetime import date, datetime

MONTHS = ("ม.ค.", "ก.พ.", "มี.ค.", "เม.ย.", "พ.ค.", "มิ.ย.", "ก.ค.", "ส.ค.", "ก.ย.", "ต.ค.", "พ.ย.", "ธ.ค.")


def _parse(value):
    if isinstance(value, (date, datetime)):
        return value
    try:
        return datetime.fromisoformat(str(value)[:19])
    except ValueError:
        return None


def th_date(value) -> str:
    d = _parse(value)
    return f"{d.day} {MONTHS[d.month - 1]} {d.year + 543}" if d else ""


def th_datetime(value) -> str:
    d = _parse(value)
    if not d:
        return ""
    return f"{th_date(d)} {d.hour:02d}:{d.minute:02d}" if isinstance(d, datetime) else th_date(d)


def qty(value) -> str:
    return f"{int(value):,}" if value is not None else "-"


def st_class(status: str) -> str:
    return {"ปกติ": "ok", "ถึง Min": "warn", "ต่ำกว่า Min": "bad", "หมด": "bad"}.get(status, "gray")
