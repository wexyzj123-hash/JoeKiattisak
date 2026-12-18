import zipfile

import openpyxl

from cbam_agent.xlsx_writer import force_full_calc, inspect_cell, read_sheet_xml, set_cell, write_workbook


def _make(tmp_path):
    p = tmp_path / "t.xlsx"
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "D_Processes"
    ws["L16"] = 1.5
    ws["L17"] = "=L16*2"
    ws["A18"] = "y"
    ws["A20"] = "x"
    wb.save(p)
    return p


def test_inspect_kinds(tmp_path):
    xml = read_sheet_xml(_make(tmp_path), "D_Processes")
    assert inspect_cell(xml, "L16")["kind"] == "value"
    assert inspect_cell(xml, "L17")["kind"] == "formula"
    assert inspect_cell(xml, "Z99")["kind"] == "missing"


def test_write_value_formula_and_insert(tmp_path):
    src = _make(tmp_path)
    dst = tmp_path / "o.xlsx"
    write_workbook(src, dst, [("D_Processes", "L16", 0.1234567890123, None),
                              ("D_Processes", "L18", 3.0, "L16+1"),
                              ("D_Processes", "C20", 7, None)])
    wb = openpyxl.load_workbook(dst)
    ws = wb["D_Processes"]
    assert ws["L16"].value == 0.1234567890123
    assert ws["L18"].value == "=L16+1"
    assert ws["C20"].value == 7 and ws["A20"].value == "x"
    with zipfile.ZipFile(dst) as z:
        assert 'fullCalcOnLoad="1"' in z.read("xl/workbook.xml").decode()


def test_set_cell_keeps_style_and_drops_string_type():
    xml = '<row r="5"><c r="L5" s="12" t="s"><v>3</v></c></row>'
    out = set_cell(xml, "L5", 2.5)
    assert out == '<row r="5"><c r="L5" s="12"><v>2.5</v></c></row>'


def test_force_full_calc_existing():
    assert force_full_calc('<workbook><calcPr calcId="1"/></workbook>') == \
        '<workbook><calcPr fullCalcOnLoad="1" calcId="1"/></workbook>'


def test_missing_row_raises(tmp_path):
    import pytest
    from cbam_agent.xlsx_writer import CellWriteError
    with pytest.raises(CellWriteError):
        write_workbook(_make(tmp_path), tmp_path / "o.xlsx", [("D_Processes", "B50", 1, None)])
