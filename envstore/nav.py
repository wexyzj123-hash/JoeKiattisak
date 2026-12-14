"""envstore/nav.py — เมนูด้านข้าง (ซ่อนรายการที่ไม่มีสิทธิ์)"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass
class Item:
    label: str
    href: str
    icon: str = "file"
    active: bool = False


@dataclass
class Group:
    title: str
    items: list
    open: bool = True


MENU = (
    ("ภาพรวม", (("หน้าแรก", "/", "overview", "store.view"),)),
    ("สโตร์กลาง", (("ยอดคงเหลือ", "/store", "layers", "store.view"), ("รับเข้า", "/store/receive", "plus", "store.move"),
                  ("จ่ายออก", "/store/issue", "logout", "store.move"), ("นับสต็อก", "/store/count", "check", "store.move"))),
    ("ตู้ฉุกเฉิน", (("แดชบอร์ดตู้", "/cabinets", "overview", "store.view"), ("ตรวจตู้", "/inspections", "clipboard", "store.view"),
                  ("ใบเบิก / ของที่ต้องเบิก", "/requisitions", "file", "store.view"), ("Control List", "/control-list", "check", "store.view"))),
    ("ผลตรวจจาก Forms", (("ตารางพัก/สุ่มตรวจ", "/intake", "layers", "intake.manage"), ("ทะเบียนผู้มีสิทธิ์ตรวจ", "/admin/inspectors", "users", "intake.manage"),
                       ("เชื่อม Microsoft 365", "/admin/m365", "puzzle", "m365.manage"))),
    ("จัดซื้อ", (("รายการขอราคา", "/rfq", "clipboard", "store.view"),)),
    ("ผู้ดูแลระบบ", (("รายการอุปกรณ์", "/admin/items", "sliders", "items.manage"), ("ตู้ฉุกเฉิน (ผู้ดูแล)", "/admin/cabinets", "building", "cabinets.manage"), ("ตั้งค่าระบบ", "/admin/settings", "sliders", "settings.manage"), ("ผู้ใช้งาน", "/admin/users", "users", "users.manage"))),
)


def nav_items(perms, path: str) -> list[Group]:
    best = ""
    for _, items in MENU:
        for _l, href, _i, perm in items:
            if perm in perms and (path == href or (href != "/" and path.startswith(href + "/"))) and len(href) > len(best):
                best = href
    out = []
    for title, items in MENU:
        shown = [Item(l, h, i, h == best) for l, h, i, p in items if p in perms]
        if shown:
            out.append(Group(title, shown))
    return out
