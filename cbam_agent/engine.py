"""Plan, validate, write and verify the quarterly update."""
import os
import re
import xml.etree.ElementTree as ET
import zipfile
from dataclasses import dataclass, field
from datetime import date, datetime

import openpyxl

from . import template as T
from .issues import Change, Collector
from .master import Master, read_master
from .xlsx_writer import CellWriteError, inspect_cell, read_sheet_xml, sheet_paths, write_workbook

BIG_CHANGE = 0.30  # warn when a production total moves more than 30 % against last quarter


def excel_serial(d: date) -> int:
    return (d - date(1899, 12, 30)).days


@dataclass
class FilePlan:
    template: T.Template
    out_name: str
    cn_codes: list
    edits: list = field(default_factory=list)    # (sheet, cell, value, formula)
    changes: list = field(default_factory=list)  # Change


@dataclass
class Result:
    master: Master | None
    plans: list
    collector: Collector
    outputs: dict = field(default_factory=dict)  # out_name -> path

    @property
    def ok(self):
        return not self.collector.has_critical


def _rel_diff(a, b):
    return abs(a - b) / max(abs(a), abs(b), 1e-12)


def _old_num(v):
    if isinstance(v, datetime):
        return excel_serial(v.date())
    return v


def output_name(tpl_filename, cn_codes, period_label, index):
    m = re.match(r"^(\d+)\.(.+?)_CN_", os.path.basename(tpl_filename))
    prefix = m.group(1) if m else f"{index + 1:02d}"
    site = m.group(2) if m else "AIA1"
    return f"{prefix}.{site}_CN_{'&'.join(cn_codes)}_Update_{period_label}.xlsx"


def plan(master_path, master_name, templates):
    """templates: list of (path, filename). Returns Result with plans and issues, writes nothing."""
    col = Collector()
    master = read_master(master_path, master_name, col)
    tpls = [T.read_template(p, n, col) for p, n in templates]
    if master is None or any(t is None for t in tpls) or col.has_critical:
        return Result(master, [], col)

    by_name = master.by_name()
    start, end = master.period
    seen = {}
    plans = []

    for idx, tpl in enumerate(sorted(tpls, key=lambda t: os.path.basename(t.filename))):
        fn = tpl.filename
        names = [b.name for b in tpl.processes]
        cns = []
        for n in names:
            p = by_name.get(n)
            if p is None:
                col.critical(fn, n, f"กระบวนการ '{n}' ในแม่แบบไม่มีในตารางปันส่วนของไฟล์หลัก")
                continue
            if n in seen:
                col.critical(fn, n, f"กระบวนการ '{n}' อยู่ทั้งในไฟล์นี้และ {seen[n]}")
            seen[n] = fn
            if p.cn not in cns:
                cns.append(p.cn)
        fp = FilePlan(tpl, output_name(fn, cns, master.period_label, idx), cns)
        plans.append(fp)

        def edit(sheet, row_or_ref, value, item, field_, old, source, formula=None):
            ref = row_or_ref if isinstance(row_or_ref, str) else f"L{row_or_ref}"
            fp.edits.append((sheet, ref, value, formula))
            fp.changes.append(Change(fp.out_name, sheet, ref, item, field_, _old_num(old), value, source, formula))

        # Reporting period
        edit(T.INST, T.PERIOD_START, excel_serial(start), "Reporting period", "Start", tpl.period_old[0],
             f"ชื่อไฟล์หลัก ({master.period_label}) → {start.isoformat()}")
        edit(T.INST, T.PERIOD_END, excel_serial(end), "Reporting period", "End", tpl.period_old[1],
             f"ชื่อไฟล์หลัก ({master.period_label}) → {end.isoformat()}")

        pairs = _pair_precursors(tpl, by_name, col)
        zero_elec = []

        for pb, cb in pairs:
            p = by_name.get(pb.name)
            if p is None or None in (p.total, p.cbam, p.see_direct, p.see_indirect, p.supplier_ef):
                continue
            item = pb.name
            total = p.total
            total_src = ("ตารางซ้าย: Σ max(Total pcs, CBAM pcs) × น้ำหนัก/ชิ้น" if p.total_from_parts else p.ref("total"))

            # ---- value checks ----
            if p.total < 0 or p.cbam < 0:
                col.critical(fn, item, f"ค่าติดลบในไฟล์หลัก: Total {p.total}, CBAM {p.cbam} (แถว {p.row})")
            elif p.cbam > p.total:
                # Service parts shipped as CBAM without production planning (e.g. Total pcs 0, CBAM pcs 7).
                # Production can't be below what went to market, so Total = CBAM and Non-CBAM = 0.
                total = p.cbam
                total_src = f"{p.ref('cbam')} (เพราะ CBAM > Total {p.ref('total')} = {p.total})"
                col.warning(fn, item, f"CBAM ({p.cbam}) มากกว่า Total ({p.total}) ในไฟล์หลัก แถว {p.row} — "
                                      f"ใช้ Total = CBAM = {p.cbam} และ Non-CBAM = 0 เพื่อไม่ให้ติดลบ")
            elif p.total == 0:
                col.warning(fn, item, f"น้ำหนักผลิตรวมเป็น 0 (แถว {p.row})")
            non = total - p.cbam
            if not p.total_from_parts and total == p.total and p.non_cbam is not None and abs(p.non_cbam - non) > 1e-9 * max(1, abs(non)):
                col.warning(fn, item, f"Non-CBAM ในไฟล์หลัก ({p.non_cbam}) ≠ Total − CBAM ({non}); ใช้ Total − CBAM")
            if p.supplier_ef <= 0:
                col.critical(fn, item, f"ค่าไฟฟ้า supplier (คอลัมน์ {p.cols['supplier_ef']}) ต้องมากกว่า 0 เพื่อคำนวณ MWh/t")
                continue
            old_total = pb.old.get("total")
            if isinstance(old_total, (int, float)) and old_total > 0 and _rel_diff(old_total, total) > BIG_CHANGE:
                col.warning(fn, item, f"น้ำหนักผลิตรวมเปลี่ยนจาก {old_total:.6g} เป็น {total:.6g} ตัน "
                                      f"({(total - old_total) / old_total:+.0%}) เทียบกับไฟล์ไตรมาสก่อน")
            if (pb.old.get("elec") or 0) == 0:
                zero_elec.append(item)

            # ---- D_Processes ----
            edit(T.PROC, pb.rows["total"], total, item, "Total production (t)", pb.old["total"], total_src)
            edit(T.PROC, pb.rows["to_market"], p.cbam, item, "Produced for the market / CBAM (t)", pb.old["to_market"], p.ref("cbam"))
            edit(T.PROC, pb.rows["non_cbam"], non, item, "Consumed for non-CBAM goods (t)", pb.old["non_cbam"],
                 f"Total − {p.ref('cbam')}", formula=f"L{pb.rows['total']}-L{pb.rows['to_market']}")
            edit(T.PROC, pb.rows["elec_ef"], master.plant_ef, item, "Emission factor of electricity (tCO2/MWh)",
                 pb.old["elec_ef"], master.plant_ef_ref)

            # ---- E_PurchPrec ----
            pi = cb.name
            edit(T.PREC, cb.rows["total"], total, pi, "Total purchase (t)", cb.old["total"], total_src)
            if item not in cb.use_rows:
                col.critical(fn, pi, f"ไม่พบแถวการใช้ precursor สำหรับกระบวนการ {item} ในชีต {T.PREC}")
            for use_name, r in cb.use_rows.items():
                own = use_name == item
                edit(T.PREC, r, p.cbam if own else 0, pi, f"Consumed in {use_name} (t)", cb.old.get(f"use:{use_name}"),
                     p.ref("cbam") if own else "0 (ไม่ใช่กระบวนการของ precursor นี้)")
            if item in cb.use_rows:
                edit(T.PREC, cb.rows["other"], non, pi, "Consumed for other purposes (t)", cb.old["other"],
                     f"Total − {p.ref('cbam')}", formula=f"L{cb.rows['total']}-L{cb.use_rows[item]}")
            edit(T.PREC, cb.rows["see_direct"], p.see_direct, pi, "SEE (direct) tCO2e/t", cb.old["see_direct"], p.ref("see_direct"))
            ef_row = cb.rows["supplier_ef"]
            edit(T.PREC, cb.rows["spec_elec"], p.see_indirect / p.supplier_ef, pi, "Specific electricity consumption (MWh/t)",
                 cb.old["spec_elec"], f"{p.ref('see_indirect')} ÷ {p.ref('supplier_ef')}",
                 formula=f"{p.see_indirect!r}/L{ef_row}")
            edit(T.PREC, ef_row, p.supplier_ef, pi, "Electricity EF supplier (tCO2e/MWh)", cb.old["supplier_ef"], p.ref("supplier_ef"))

        if zero_elec:
            col.warning(fn, "Electricity consumption",
                        f"ช่อง Electricity consumption (MWh) ยังเป็น 0 ใน {len(zero_elec)} กระบวนการ "
                        f"({', '.join(zero_elec)}) — คงไว้ตามที่ตกลง")
        _check_cell_kinds(fp, col)

    for p in master.processes:
        if p.process.strip() not in seen:
            col.critical(master.filename, p.process.strip(),
                         f"กระบวนการนี้ (CN {p.cn}) ไม่มีในแม่แบบไฟล์ใดเลย — ต้องเพิ่มในชีต A_InstData ของไฟล์ที่ถูกต้องก่อน")

    names = [fp.out_name for fp in plans]
    for n in set(names):
        if names.count(n) > 1:
            col.critical(n, "ชื่อไฟล์", "มีไฟล์ผลลัพธ์ชื่อซ้ำกัน")
    return Result(master, plans, col)


def _pair_precursors(tpl, by_name, col):
    """Match each process block with its purchased-precursor block.

    Blocks are matched by precursor name (master column X). When the same steel grade feeds
    several processes, the block that already supplied this process last quarter wins, then
    the first block of that name not yet used.
    """
    fn = tpl.filename
    free = list(tpl.precursors)
    pairs = []
    for pb in tpl.processes:
        p = by_name.get(pb.name)
        if p is None:
            continue
        want = p.precursor.strip()
        cands = [b for b in free if b.name == want]
        if not cands:
            have = ", ".join(sorted({b.name for b in tpl.precursors})) or "-"
            col.critical(fn, pb.name, f"ไม่พบ precursor '{want}' ในชีต {T.PREC} (แม่แบบมี: {have}) — "
                         "ต้องเพิ่มหรือแก้ชื่อใน A_InstData ก่อน")
            continue
        prev = [b for b in cands if (b.old.get(f"use:{pb.name}") or 0) != 0]
        cb = (prev or cands)[0]
        free.remove(cb)
        pairs.append((pb, cb))
    for b in free:
        col.warning(fn, b.name, f"precursor block ที่ {b.index + 1} ({b.name}) ไม่ได้จับคู่กับกระบวนการใด จึงไม่ได้อัปเดต")
    return pairs


def _check_cell_kinds(fp: FilePlan, col):
    xml_cache = {}
    for sheet, ref, _v, formula in fp.edits:
        if sheet not in xml_cache:
            xml_cache[sheet] = read_sheet_xml(fp.template.path, sheet)
        kind = inspect_cell(xml_cache[sheet], ref)["kind"]
        if kind == "shared" or (kind == "formula" and not formula):
            col.critical(fp.template.filename, f"{sheet}!{ref}",
                         "เซลล์นี้เป็นสูตรในแม่แบบ ระบบจะไม่เขียนทับ — ตรวจว่าแม่แบบถูกแก้โครงสร้างหรือไม่")


def generate(result: Result, out_dir):
    """Write output files. Only call when result.ok."""
    if not result.ok:
        raise RuntimeError("ยังมีปัญหาร้ายแรง ไม่สร้างไฟล์")
    os.makedirs(out_dir, exist_ok=True)
    for fp in result.plans:
        dst = os.path.join(out_dir, fp.out_name)
        try:
            write_workbook(fp.template.path, dst, fp.edits)
        except CellWriteError as e:
            result.collector.critical(fp.out_name, "เขียนไฟล์", str(e))
            continue
        verify(fp, dst, result.collector)
        result.outputs[fp.out_name] = dst
    return result


def verify(fp: FilePlan, path, col):
    """Re-open the written file and compare every written cell with what was planned."""
    with zipfile.ZipFile(path) as z:
        for part in sheet_paths(z).values():
            try:
                ET.fromstring(z.read(part))
            except ET.ParseError as e:
                col.critical(fp.out_name, part, f"XML เสียหลังเขียน: {e}")
                return
    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    cache = {}
    bad = 0
    for sheet, ref, value, _f in fp.edits:
        if sheet not in cache:
            cache[sheet] = {c.coordinate: c.value for row in wb[sheet].iter_rows(max_col=12) for c in row
                            if hasattr(c, "coordinate")}
        got = _old_num(cache[sheet].get(ref))
        if not isinstance(got, (int, float)) or abs(got - value) > 1e-12 * max(1, abs(value)):
            bad += 1
            col.critical(fp.out_name, f"{sheet}!{ref}", f"ตรวจซ้ำแล้วค่าไม่ตรง: ต้องเป็น {value} แต่อ่านได้ {got!r}")
    if not bad:
        col.info(fp.out_name, "ตรวจซ้ำ", f"เปิดไฟล์ที่สร้างแล้วอ่านกลับครบ {len(fp.edits)} ช่อง ค่าตรงทั้งหมด")
