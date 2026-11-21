"""envstore/perms.py — บทบาทและสิทธิ์"""
from __future__ import annotations

PERMISSIONS = ("store.view", "store.move", "rfq.manage", "items.manage", "users.manage",
               "inspect.submit", "inspect.confirm", "cabinets.manage", "req.manage", "req.confirm", "settings.manage", "inspect.reopen", "intake.manage", "m365.manage")
ROLES = {
    "admin": frozenset(PERMISSIONS),
    "storekeeper": frozenset({"store.view", "store.move", "rfq.manage", "req.manage", "req.confirm", "inspect.submit", "inspect.reopen", "intake.manage"}),
    "supervisor": frozenset({"store.view", "inspect.submit", "inspect.confirm", "req.confirm"}),
    "inspector": frozenset({"store.view", "inspect.submit", "req.confirm"}),
    "viewer": frozenset({"store.view"}),
}
ROLE_TH = {"admin": "ผู้ดูแลระบบ", "storekeeper": "เจ้าหน้าที่สโตร์ (สิ่งแวดล้อม)", "supervisor": "หัวหน้างาน (SV) ผู้ยืนยันผลตรวจ",
           "inspector": "ผู้ตรวจตู้", "viewer": "ผู้ดูข้อมูล"}


def can(user, perm: str) -> bool:
    return bool(user) and perm in ROLES.get(user["role"], frozenset())
