"""envstore/perms.py — บทบาทและสิทธิ์"""
from __future__ import annotations

PERMISSIONS = ("store.view", "store.move", "rfq.manage", "items.manage", "users.manage")
ROLES = {"admin": frozenset(PERMISSIONS), "storekeeper": frozenset({"store.view", "store.move", "rfq.manage"}), "viewer": frozenset({"store.view"})}
ROLE_TH = {"admin": "ผู้ดูแลระบบ", "storekeeper": "เจ้าหน้าที่สโตร์ (สิ่งแวดล้อม)", "viewer": "ผู้ดูข้อมูล"}


def can(user, perm: str) -> bool:
    return bool(user) and perm in ROLES.get(user["role"], frozenset())
