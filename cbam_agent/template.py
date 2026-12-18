"""Read the layout of an EU CBAM communication template (the 3 per-CN-code files)."""
from dataclasses import dataclass, field

import openpyxl

from .issues import Collector

INST, PROC, PREC = "A_InstData", "D_Processes", "E_PurchPrec"

# Row offsets inside one block, measured from the row holding the block's name (column G).
PROC_STEP, PROC_FIRST = 65, 11
PROC_ROWS = {
    "total": (5, None),  # label in E is "<name> | <category>"
    "to_market": (16, "produced for the market"),
    "non_cbam": (30, "consumed for non-cbam goods"),
    "elec": (54, "electricity consumption"),
    "elec_ef": (55, "emission factor of the electricity"),
}
PREC_STEP, PREC_FIRST = 44, 14
PREC_ROWS = {
    "total": (3, None),
    "other": (24, "consumed for other purposes"),
    "see_direct": (35, "specific embedded direct emissions"),
    "spec_elec": (36, "specific electricity consumption"),
    "supplier_ef": (37, "electricity emission factor"),
}
PREC_USE_ROWS = range(14, 24)   # one row per production process that may consume the precursor
PERIOD_ROW, PERIOD_START, PERIOD_END = 9, "I9", "L9"


@dataclass
class Block:
    index: int
    base: int
    name: str
    rows: dict              # key -> excel row
    old: dict               # key -> current value in column L
    use_rows: dict = field(default_factory=dict)  # process name -> excel row (precursor blocks only)


@dataclass
class Template:
    filename: str
    path: str
    processes: list
    precursors: list
    period_old: tuple


def _s(v):
    return v.strip() if isinstance(v, str) else ("" if v is None else str(v).strip())


def _grid(ws, max_col=12):
    return {i + 1: list(r) for i, r in enumerate(ws.iter_rows(max_col=max_col, values_only=True))}


def _blocks(grid, first, step, spec, fn, sheet, col: Collector, use_rows=None):
    blocks = []
    k = 0
    while True:
        base = first + step * k
        if base not in grid:
            break
        name = _s(grid[base][6])  # column G
        if not name:
            break
        rows, old = {}, {}
        for key, (off, label) in spec.items():
            r = base + off
            row = grid.get(r, [None] * 12)
            text = _s(row[4]).lower()  # column E
            ok = text.startswith(name.lower()) if label is None else text.startswith(label)
            if not ok:
                col.critical(fn, f"{sheet} {name}", f"แถว {r} ไม่ใช่ช่อง '{label or name}' ตามที่คาด (พบ {row[4]!r}) — โครงสร้างแม่แบบอาจเปลี่ยน")
            rows[key], old[key] = r, row[11]
        b = Block(k, base, name, rows, old)
        if use_rows is not None:
            for off in use_rows:
                r = base + off
                n = _s(grid.get(r, [None] * 12)[4])
                if n:
                    b.use_rows[n] = r
                    b.old[f"use:{n}"] = grid[r][11]
        blocks.append(b)
        k += 1
    return blocks


def read_template(path, filename, col: Collector):
    fn = filename
    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    for s in (INST, PROC, PREC):
        if s not in wb.sheetnames:
            col.critical(fn, s, "ไม่พบชีตนี้ในไฟล์ — ไม่ใช่แม่แบบ CBAM Communication Template")
            return None
    inst = _grid(wb[INST])
    if "reporting period" not in " ".join(_s(v).lower() for v in inst.get(PERIOD_ROW, [])):
        col.critical(fn, INST, f"แถว {PERIOD_ROW} ไม่ใช่ช่อง Reporting period ตามที่คาด")
    period_old = (inst.get(PERIOD_ROW, [None] * 12)[8], inst.get(PERIOD_ROW, [None] * 12)[11])

    procs = _blocks(_grid(wb[PROC]), PROC_FIRST, PROC_STEP, PROC_ROWS, fn, PROC, col)
    precs = _blocks(_grid(wb[PREC]), PREC_FIRST, PREC_STEP, PREC_ROWS, fn, PREC, col, use_rows=PREC_USE_ROWS)
    if not procs:
        col.critical(fn, PROC, "ไม่พบกระบวนการผลิตในแม่แบบ (ช่องชื่อว่าง) — ถ้าเพิ่งสร้างไฟล์ด้วยโปรแกรมอื่น ให้เปิดใน Excel แล้ว Save ก่อน")
    return Template(filename, path, procs, precs, period_old)
