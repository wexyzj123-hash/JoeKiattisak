"""Validation report as an Excel workbook."""
from io import BytesIO

from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill

LEVEL_TH = {"critical": "ร้ายแรง", "warning": "คำเตือน", "info": "ข้อมูล"}
FILL = {"critical": "F8CBAD", "warning": "FFE699", "info": "C6EFCE"}


def build_report(result) -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.title = "Summary"
    m = result.master
    issues = result.collector.issues
    rows = [
        ("Master file", m.filename if m else "-"),
        ("Period", m.period_label if m else "-"),
        ("Reporting period", f"{m.period[0]} – {m.period[1]}" if m else "-"),
        ("Plant electricity EF (tCO2/MWh)", m.plant_ef if m else "-"),
        ("Status", "OK — files created" if result.ok and result.outputs else ("Blocked: critical issues" if not result.ok else "Checked, not generated")),
        ("Critical", sum(i.level == "critical" for i in issues)),
        ("Warnings", sum(i.level == "warning" for i in issues)),
    ]
    for fp in result.plans:
        rows.append((f"Output: {fp.out_name}", f"{len(fp.edits)} cells"))
    for r in rows:
        ws.append(r)
    ws.column_dimensions["A"].width = 45
    ws.column_dimensions["B"].width = 70

    wi = wb.create_sheet("Issues")
    wi.append(["Level", "File", "Item", "Message"])
    for i in issues:
        wi.append([LEVEL_TH.get(i.level, i.level), i.file, i.item, i.message])
        wi.cell(wi.max_row, 1).fill = PatternFill("solid", fgColor=FILL.get(i.level, "FFFFFF"))
    for c, w in zip("ABCD", (12, 50, 28, 110)):
        wi.column_dimensions[c].width = w

    wc = wb.create_sheet("Changes")
    wc.append(["File", "Sheet", "Cell", "Item", "Field", "Old value", "New value", "Source (master)", "Formula written"])
    for fp in result.plans:
        for c in fp.changes:
            wc.append([c.file, c.sheet, c.cell, c.item, c.field, c.old, c.new, c.source,
                       ("=" + c.formula) if c.formula else ""])
            if isinstance(c.old, (int, float)) and isinstance(c.new, (int, float)) and abs(c.old - c.new) > 1e-12:
                wc.cell(wc.max_row, 7).font = Font(bold=True)
    for c, w in zip("ABCDEFGHI", (48, 14, 8, 22, 42, 20, 20, 40, 24)):
        wc.column_dimensions[c].width = w
    for s in (wi, wc):
        for cell in s[1]:
            cell.font = Font(bold=True)
        s.freeze_panes = "A2"
    for row in wc.iter_rows(min_row=2):
        if row[8].value:
            row[8].data_type = "s"  # show the formula as text, do not evaluate in the report

    buf = BytesIO()
    wb.save(buf)
    return buf.getvalue()


def report_context(result, max_changes=400) -> dict:
    """Compact JSON-able summary handed to the LLM (no raw spreadsheets)."""
    m = result.master
    return {
        "master_file": m.filename if m else None,
        "period": m.period_label if m else None,
        "plant_electricity_ef": m.plant_ef if m else None,
        "status": "ok" if result.ok else "blocked",
        "outputs": [fp.out_name for fp in result.plans],
        "issues": [i.to_dict() for i in result.collector.issues],
        "changes": [c.to_dict() for fp in result.plans for c in fp.changes][:max_changes],
    }
