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


def list_items(db, include_inactive: bool = False):
    q = "SELECT * FROM items" + ("" if include_inactive else " WHERE active=1") + " ORDER BY sort, id"
    return db.execute(q).fetchall()


def _int_or_none(raw: str):
    raw = (raw or "").strip()
    if raw == "" or raw == "-":
        return None, None
    from .ledger import MAX_QTY, ascii_int
    n = ascii_int(raw)
    if n is None or n > MAX_QTY:
        return None, f"ตัวเลข Min/Max ต้องเป็นจำนวนเต็มตั้งแต่ 0 ถึง {MAX_QTY:,}"
    return n, None


def validate_item(form, existing_id=None, db=None):
    errors: list[str] = []
    g = lambda k: (form.get(k) or "").strip()
    code, name, unit = g("code"), g("name_th"), g("unit")
    if not code or len(code) > 20:
        errors.append("กรุณากรอกรหัสรายการ (ไม่เกิน 20 ตัวอักษร)")
    elif db is not None and db.execute("SELECT 1 FROM items WHERE lower(code)=lower(?) AND id IS NOT ?", (code, existing_id)).fetchone():
        errors.append("รหัสรายการนี้ถูกใช้แล้ว")
    if not name or len(name) > 120:
        errors.append("กรุณากรอกชื่อรายการ (ไม่เกิน 120 ตัวอักษร)")
    if not unit or len(unit) > 20:
        errors.append("กรุณากรอกหน่วย (ไม่เกิน 20 ตัวอักษร)")
    mn, e1 = _int_or_none(g("min_qty"))
    mx, e2 = _int_or_none(g("max_qty"))
    errors += [e for e in (e1, e2) if e]
    if not e2 and (mx is None or mx < 1):
        errors.append("Max ต้องเป็นจำนวนเต็มตั้งแต่ 1 ขึ้นไป")
    elif not e1 and not e2 and mx < (mn or 0):
        errors.append("Max ต้องไม่น้อยกว่า Min")
    spec = g("spec")
    if len(spec) > 500:
        errors.append("ข้อกำหนดยาวเกิน 500 ตัวอักษร")
    sort = g("sort")
    data = {"code": code, "name_th": name, "unit": unit, "min_qty": mn, "max_qty": mx, "spec": spec,
            "consumable": 1 if form.get("consumable") else 0, "active": 1 if form.get("active") else 0,
            "sort": __import__("envstore.ledger", fromlist=["ascii_int"]).ascii_int(sort, 5) or 0}
    return data, errors


def save_item(db, data: dict, item_id=None) -> int:
    if item_id is None:
        cur = db.execute("INSERT INTO items(code, name_th, unit, min_qty, max_qty, spec, consumable, active, sort) VALUES(?,?,?,?,?,?,?,?,?)",
                         (data["code"], data["name_th"], data["unit"], data["min_qty"], data["max_qty"], data["spec"], data["consumable"], data["active"], data["sort"]))
        return cur.lastrowid
    db.execute("UPDATE items SET code=?, name_th=?, unit=?, min_qty=?, max_qty=?, spec=?, consumable=?, active=?, sort=? WHERE id=?",
               (data["code"], data["name_th"], data["unit"], data["min_qty"], data["max_qty"], data["spec"], data["consumable"], data["active"], data["sort"], item_id))
    return item_id
