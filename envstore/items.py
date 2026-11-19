"""envstore/items.py — ข้อมูลหลักรายการอุปกรณ์ (เติมจากระเบียบข้อ 7.7.1)"""
from __future__ import annotations

# (ชื่อ, หน่วย, Min (None = "-"), Max, เป็นของสิ้นเปลือง)
REGULATION_ITEMS = (
    ("พลั่ว (Shovel)", "ชิ้น", 1, 2, False),
    ("ผ้าถู (Absorbent Clothes)", "ผืน", 100, 600, True),
    ("รองเท้าบูท (Boots)", "คู่", 1, 4, False),
    ("ถุงมือยาง (Rubber Gloves)", "คู่", 2, 12, True),
    ("ถุงขยะ (Bag)", "แพ็ค", 1, 12, True),
    ("โรลปลั๊กไฟ (Power Plug Roll)", "ม้วน", 1, 2, False),
    ("สายยาง (Tube)", "ม้วน", None, 1, False),
    ("ปั๊มสูบน้ำ (Pump)", "เครื่อง", 1, 2, False),
    ("สลิงผ้าใบ (Webbing Sling)", "เส้น", None, 1, False),
    ("ไฟฉาย (Spot light)", "ชิ้น", 1, 2, False),
    ("กระสอบทราย (Sand Bag)", "กระสอบ", 200, 600, True),
)


def seed_regulation_items(con) -> None:
    if con.execute("SELECT 1 FROM items LIMIT 1").fetchone():
        return
    for i, (name, unit, mn, mx, cons) in enumerate(REGULATION_ITEMS, 1):
        con.execute("INSERT INTO items(code, name_th, unit, min_qty, max_qty, consumable, sort) VALUES(?,?,?,?,?,?,?)",
                    (f"EQ-{i:02d}", name, unit, mn, mx, int(cons), i))


def effective_min(row) -> int:
    return row["min_qty"] or 0
