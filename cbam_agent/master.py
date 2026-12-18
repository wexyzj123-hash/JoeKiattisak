"""Read the master file 'CBAM data <site> - <YYYY>Q<n>.xlsx'."""
import re
from dataclasses import dataclass, field
from datetime import date

import openpyxl
from openpyxl.utils import get_column_letter

from .issues import Collector

QUARTER_MONTHS = {1: ("Jan", "Mar"), 2: ("Apr", "Jun"), 3: ("Jul", "Sep"), 4: ("Oct", "Dec")}
QUARTER_DATES = {1: ((1, 1), (3, 31)), 2: ((4, 1), (6, 30)), 3: ((7, 1), (9, 30)), 4: ((10, 1), (12, 31))}

# Right-hand allocation table, relative to the "Production Process" column.
RIGHT_COLS = {
    "cn": -1, "process": 0, "precursor": 1, "count": 2, "total": 3, "cbam": 4,
    "non_cbam": 5, "share": 6, "see_direct": 7, "see_indirect": 8, "supplier_ef": 9,
}


@dataclass
class ProcessRow:
    row: int
    cn: str
    process: str
    precursor: str
    total: float
    cbam: float
    non_cbam: float
    see_direct: float
    see_indirect: float
    supplier_ef: float
    cols: dict = field(default_factory=dict)

    def ref(self, key):
        return f"{self.cols[key]}{self.row}"


@dataclass
class Master:
    filename: str
    year: int
    quarter: int
    sheet: str
    processes: list
    plant_ef: float
    plant_ef_ref: str

    @property
    def period_label(self):
        return f"{self.year}Q{self.quarter}"

    @property
    def period(self):
        (m1, d1), (m2, d2) = QUARTER_DATES[self.quarter]
        return date(self.year, m1, d1), date(self.year, m2, d2)

    def by_name(self):
        return {p.process.strip(): p for p in self.processes}


def parse_period(filename):
    m = re.search(r"(20\d{2})\s*[_ -]?\s*Q([1-4])", filename, re.I)
    if not m:
        return None
    return int(m.group(1)), int(m.group(2))


def _num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def read_master(path, filename, col: Collector):
    fn = filename
    period = parse_period(filename)
    if not period:
        col.critical(fn, "ชื่อไฟล์", "อ่านปีและไตรมาสจากชื่อไฟล์หลักไม่ได้ (ต้องมีรูปแบบ เช่น 2026Q2)")
        return None
    year, quarter = period

    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    cbam_ws = next((ws for ws in wb.worksheets if ws.title.strip().upper().startswith("CBAM")), None)
    elec_ws = next((ws for ws in wb.worksheets if ws.title.strip().lower().startswith("electricity")), None)
    if cbam_ws is None or elec_ws is None:
        col.critical(fn, "ชีต", "ไม่พบชีตที่ขึ้นต้นด้วย 'CBAM' หรือ 'Electricity' ในไฟล์หลัก")
        return None

    m1, m2 = QUARTER_MONTHS[quarter]
    yy = f"{year % 100:02d}"
    for ws in (cbam_ws, elec_ws):
        if not (m1 in ws.title and m2 in ws.title and yy in ws.title):
            col.warning(fn, ws.title, f"ชื่อชีตไม่ตรงกับไตรมาส {year}Q{quarter} (คาดว่ามี {m1}-{m2}'{yy})")

    rows = [list(r) for r in cbam_ws.iter_rows(values_only=True)]

    # Locate the right-hand table header: the right-most "Production Process" header cell.
    hdr_row = hdr_col = None
    for ri, r in enumerate(rows[:20]):
        for ci, v in enumerate(r):
            if isinstance(v, str) and v.strip().lower() == "production process":
                if hdr_col is None or ci > hdr_col:
                    hdr_row, hdr_col = ri, ci
    if hdr_col is None or hdr_col < 1:
        col.critical(fn, cbam_ws.title, "ไม่พบหัวตาราง 'Production Process' ของตารางปันส่วนด้านขวา")
        return None
    hdr = rows[hdr_row]
    expect = {"cn": "cn code", "precursor": "purchased precursors", "total": "total (ton)", "cbam": "cbam (ton)"}
    for k, text in expect.items():
        c = hdr_col + RIGHT_COLS[k]
        got = hdr[c] if c < len(hdr) else None
        if not (isinstance(got, str) and got.strip().lower() == text):
            col.critical(fn, cbam_ws.title, f"หัวคอลัมน์ {get_column_letter(c + 1)} ควรเป็น '{text}' แต่พบ {got!r}")
    if col.has_critical:
        return None

    letters = {k: get_column_letter(hdr_col + off + 1) for k, off in RIGHT_COLS.items()}

    def cell(r, key):
        c = hdr_col + RIGHT_COLS[key]
        return r[c] if c < len(r) else None

    processes = []
    cn = None
    for ri in range(hdr_row + 1, len(rows)):
        r = rows[ri]
        name = cell(r, "process")
        if name is None or (isinstance(name, str) and not name.strip()):
            break
        if cell(r, "cn") not in (None, ""):
            cn = str(cell(r, "cn")).strip()
        excel_row = ri + 1
        label = f"{str(name).strip()} (แถว {excel_row})"
        vals = {}
        for key in ("total", "cbam", "non_cbam", "see_direct", "see_indirect", "supplier_ef"):
            v = cell(r, key)
            if not _num(v):
                col.critical(fn, label, f"ค่า {key} ที่ {letters[key]}{excel_row} ไม่ใช่ตัวเลข ({v!r}) — "
                             "ถ้าเป็นสูตร ให้เปิดไฟล์ใน Excel แล้วกด Save ก่อนอัปโหลด")
                v = None
            vals[key] = v
        prec = cell(r, "precursor")
        if not isinstance(prec, str) or not prec.strip():
            col.critical(fn, label, f"ไม่พบชื่อ precursor ที่ {letters['precursor']}{excel_row}")
        if cn is None:
            col.critical(fn, label, "ไม่พบ CN Code")
        processes.append(ProcessRow(excel_row, cn or "", str(name), str(prec or ""),
                                    cols=letters, **vals))

    if not processes:
        col.critical(fn, cbam_ws.title, "ตารางปันส่วนด้านขวาไม่มีข้อมูล")
        return None

    _check_left_table(rows, hdr_row, processes, fn, col)

    # Plant electricity emission factor (weighted average) in the Electricity sheet.
    plant_ef = plant_ref = None
    erows = list(elec_ws.iter_rows())
    for ri, r in enumerate(erows):
        for c in r:
            if isinstance(c.value, str) and "weighted average" in c.value.lower():
                below = erows[ri + 1][c.column - 1] if ri + 1 < len(erows) else None
                if below is not None and _num(below.value):
                    plant_ef, plant_ref = below.value, f"'{elec_ws.title}'!{below.coordinate}"
                break
        if plant_ef is not None:
            break
    if plant_ef is None:
        col.critical(fn, elec_ws.title, "ไม่พบค่า Emission factor (weighted average) ในชีต Electricity")
        return None

    return Master(filename, year, quarter, cbam_ws.title, processes, plant_ef, plant_ref)


def _check_left_table(rows, hdr_row, processes, fn, col):
    """Recompute the right-hand totals from the left-hand part list (K, R, S) and compare."""
    hdr = rows[hdr_row]
    try:
        k = next(i for i, v in enumerate(hdr) if isinstance(v, str) and v.strip().lower() == "production process")
        r_ = next(i for i, v in enumerate(hdr) if isinstance(v, str) and v.strip().lower() == "total weight(ton)")
        s_ = next(i for i, v in enumerate(hdr) if isinstance(v, str) and v.strip().lower() == "cbam (ton)")
    except StopIteration:
        col.warning(fn, "ตารางซ้าย", "หาคอลัมน์ Production Process / Total Weight(ton) / CBAM (ton) ของตารางซ้ายไม่เจอ จึงข้ามการตรวจซ้ำ")
        return
    sums = {}
    for r in rows[hdr_row + 1:]:
        name = r[k] if k < len(r) else None
        if isinstance(name, str) and name.strip():
            t, c = sums.get(name.strip(), (0.0, 0.0))
            rv = r[r_] if _num(r[r_]) else 0.0
            sv = r[s_] if _num(r[s_]) else 0.0
            sums[name.strip()] = (t + rv, c + sv)
    for p in processes:
        if p.total is None or p.cbam is None:
            continue
        t, c = sums.get(p.process.strip(), (0.0, 0.0))
        if abs(t - p.total) > 1e-9 * max(1, abs(t)) or abs(c - p.cbam) > 1e-9 * max(1, abs(c)):
            col.warning(fn, p.process.strip(),
                        f"ผลรวมจากตารางซ้าย (Total {t}, CBAM {c}) ไม่ตรงกับตารางขวา (Total {p.total}, CBAM {p.cbam})")
