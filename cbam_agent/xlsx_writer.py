"""Patch individual cell values inside an .xlsx without re-saving it through a library.

The EU CBAM templates contain drawings that openpyxl cannot load, and re-saving through
openpyxl would drop features anyway. Editing the sheet XML in place keeps every formula,
style, drawing, defined name and hidden sheet exactly as it was.
"""
import re
import zipfile
from xml.sax.saxutils import escape

from openpyxl.utils import column_index_from_string

NS_REL = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"


class CellWriteError(Exception):
    pass


def sheet_paths(zf: zipfile.ZipFile):
    """Map sheet name -> zip path of its XML."""
    wb = zf.read("xl/workbook.xml").decode("utf-8")
    rels = zf.read("xl/_rels/workbook.xml.rels").decode("utf-8")
    targets = dict(re.findall(r'<Relationship [^>]*?Id="([^"]+)"[^>]*?Target="([^"]+)"', rels))
    targets.update({i: t for t, i in re.findall(r'<Relationship [^>]*?Target="([^"]+)"[^>]*?Id="([^"]+)"', rels)})
    out = {}
    for name, rid in re.findall(r'<sheet [^>]*?name="([^"]+)"[^>]*?r:id="([^"]+)"', wb):
        t = targets[rid].lstrip("/")
        if not t.startswith("xl/"):
            t = "xl/" + t
        name = name.replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">").replace("&quot;", '"').replace("&apos;", "'")
        out[name] = t
    return out


def _split(ref):
    m = re.fullmatch(r"([A-Z]+)(\d+)", ref)
    return m.group(1), int(m.group(2))


def _cell_re(ref):
    return re.compile(r'<c r="%s"(?=[\s/>])([^>]*?)(/>|>(.*?)</c>)' % ref, re.S)


def _fmt(v: float) -> str:
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        raise CellWriteError(f"ค่าที่จะเขียนต้องเป็นตัวเลข: {v!r}")
    return repr(float(v)) if isinstance(v, float) else str(v)


def inspect_cell(xml: str, ref: str):
    """Return dict(kind='missing'|'empty'|'value'|'formula'|'shared', attrs=...)."""
    m = _cell_re(ref).search(xml)
    if not m:
        return {"kind": "missing"}
    attrs, body = m.group(1), m.group(3) or ""
    if "<f" in body:
        kind = "shared" if 't="shared"' in body or 't="array"' in body else "formula"
    elif "<v>" in body or "<is>" in body:
        kind = "value"
    else:
        kind = "empty"
    return {"kind": kind, "attrs": attrs}


def _new_cell(ref, attrs, value, formula):
    attrs = re.sub(r'\s+t="[^"]*"', "", attrs)  # numeric cell: drop any string/bool type
    inner = (f"<f>{escape(formula)}</f>" if formula else "") + f"<v>{_fmt(value)}</v>"
    return f'<c r="{ref}"{attrs}>{inner}</c>'


def set_cell(xml: str, ref: str, value, formula: str | None = None) -> str:
    rx = _cell_re(ref)
    m = rx.search(xml)
    if m:
        return xml[:m.start()] + _new_cell(ref, m.group(1), value, formula) + xml[m.end():]
    # Cell not present: insert it into its row in column order.
    col, row = _split(ref)
    rm = re.search(r'<row r="%d"(?=[\s>/])[^>]*?(/>|>(.*?)</row>)' % row, xml, re.S)
    if not rm:
        raise CellWriteError(f"ไม่พบแถว {row} ในชีต (เซลล์ {ref})")
    new = _new_cell(ref, "", value, formula)
    if rm.group(1) == "/>":
        start_tag = xml[rm.start():rm.end() - 2] + ">"
        return xml[:rm.start()] + start_tag + new + "</row>" + xml[rm.end():]
    body_start = rm.start(2)
    body = rm.group(2)
    ci = column_index_from_string(col)
    pos = len(body)
    for cm in re.finditer(r'<c r="([A-Z]+)\d+"', body):
        if column_index_from_string(cm.group(1)) > ci:
            pos = cm.start()
            break
    return xml[:body_start + pos] + new + xml[body_start + pos:]


def force_full_calc(workbook_xml: str) -> str:
    """Ask Excel to recalculate every formula when the file is opened."""
    if "<calcPr" in workbook_xml:
        def fix(m):
            tag = m.group(0)
            if "fullCalcOnLoad" in tag:
                return re.sub(r'fullCalcOnLoad="[^"]*"', 'fullCalcOnLoad="1"', tag)
            return tag.replace("<calcPr", '<calcPr fullCalcOnLoad="1"', 1)
        return re.sub(r"<calcPr\b[^>]*/?>", fix, workbook_xml, count=1)
    return workbook_xml.replace("</workbook>", '<calcPr fullCalcOnLoad="1"/></workbook>')


def write_workbook(src_path, dst_path, edits):
    """edits: list of (sheet_name, cell_ref, value, formula_or_None)."""
    with zipfile.ZipFile(src_path) as zin:
        paths = sheet_paths(zin)
        by_part = {}
        for sheet, ref, value, formula in edits:
            if sheet not in paths:
                raise CellWriteError(f"ไม่พบชีต {sheet}")
            by_part.setdefault(paths[sheet], []).append((ref, value, formula))
        with zipfile.ZipFile(dst_path, "w", zipfile.ZIP_DEFLATED) as zout:
            for info in zin.infolist():
                data = zin.read(info.filename)
                if info.filename in by_part:
                    xml = data.decode("utf-8")
                    for ref, value, formula in by_part[info.filename]:
                        xml = set_cell(xml, ref, value, formula)
                    data = xml.encode("utf-8")
                elif info.filename == "xl/workbook.xml":
                    data = force_full_calc(data.decode("utf-8")).encode("utf-8")
                zout.writestr(info, data, compress_type=zipfile.ZIP_DEFLATED)


def read_sheet_xml(path, sheet):
    with zipfile.ZipFile(path) as z:
        return z.read(sheet_paths(z)[sheet]).decode("utf-8")
