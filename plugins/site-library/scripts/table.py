"""Writes records as an Excel file, with the standard library only."""
from __future__ import annotations

import re, zipfile
from xml.sax.saxutils import escape

NOT_XML = re.compile("[\x00-\x08\x0b\x0c\x0e-\x1f\ufffe\uffff\ud800-\udfff]")
NS = "http://schemas.openxmlformats.org"


def _column(n):
    name = ""
    while n:
        n, r = divmod(n - 1, 26)
        name = chr(65 + r) + name
    return name


def _cell(ref, v, style=""):
    if v is None or v == "" or v == []:
        return ""
    if isinstance(v, bool):
        return f'<c r="{ref}" t="b"><v>{int(v)}</v></c>'
    if isinstance(v, (int, float)) and abs(v) < 1e15:
        return f'<c r="{ref}"><v>{v}</v></c>'
    v = [f"{k} {x:g}" if isinstance(x, (int, float)) else f"{k} {x}" for k, x in v.items()] if isinstance(v, dict) else v
    text = "; ".join(map(str, v)) if isinstance(v, (list, tuple)) else str(v)
    # Always text, never a formula: what a site writes is not trusted.
    return f'<c r="{ref}" t="inlineStr"{style}><is><t xml:space="preserve">{escape(NOT_XML.sub("", text)[:32000])}</t></is></c>'


def write_xlsx(file, rows, columns):
    """One sheet: a bold header that stays in sight, filters, and numbers that are numbers."""
    last = _column(len(columns))
    lines = ['<row r="1">' + "".join(_cell(f"{_column(i)}1", c, ' s="1"') for i, c in enumerate(columns, 1)) + "</row>"]
    for n, r in enumerate(rows, 2):
        lines.append(f'<row r="{n}">' + "".join(_cell(f"{_column(i)}{n}", r.get(c)) for i, c in enumerate(columns, 1)) + "</row>")
    size = lambda c: max(9, min(48, max([len(c)] + [len(str(r.get(c) or "")) for r in rows[:200]]) + 2))
    sheet = (f'<worksheet xmlns="{NS}/spreadsheetml/2006/main"><sheetViews><sheetView workbookViewId="0"><pane ySplit="1" topLeftCell="A2" activePane="bottomLeft" state="frozen"/>'
             "</sheetView></sheetViews><cols>" + "".join(f'<col min="{i}" max="{i}" width="{size(c)}" customWidth="1"/>' for i, c in enumerate(columns, 1)) +
             f'</cols><sheetData>{"".join(lines)}</sheetData><autoFilter ref="A1:{last}{len(rows) + 1}"/></worksheet>')
    office, package = f"{NS}/officeDocument/2006/relationships", f"{NS}/package/2006"
    kind = "application/vnd.openxmlformats-officedocument.spreadsheetml."
    parts = {
        "[Content_Types].xml": f'<Types xmlns="{package}/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
                               f'<Default Extension="xml" ContentType="application/xml"/><Override PartName="/xl/workbook.xml" ContentType="{kind}sheet.main+xml"/>'
                               f'<Override PartName="/xl/worksheets/sheet1.xml" ContentType="{kind}worksheet+xml"/><Override PartName="/xl/styles.xml" ContentType="{kind}styles+xml"/></Types>',
        "_rels/.rels": f'<Relationships xmlns="{package}/relationships"><Relationship Id="rId1" Type="{office}/officeDocument" Target="xl/workbook.xml"/></Relationships>',
        "xl/workbook.xml": f'<workbook xmlns="{NS}/spreadsheetml/2006/main" xmlns:r="{office}"><sheets><sheet name="Records" sheetId="1" r:id="rId1"/></sheets></workbook>',
        "xl/_rels/workbook.xml.rels": f'<Relationships xmlns="{package}/relationships"><Relationship Id="rId1" Type="{office}/worksheet" Target="worksheets/sheet1.xml"/>'
                                      f'<Relationship Id="rId2" Type="{office}/styles" Target="styles.xml"/></Relationships>',
        "xl/styles.xml": f'<styleSheet xmlns="{NS}/spreadsheetml/2006/main"><fonts count="2"><font><sz val="11"/><name val="Calibri"/></font><font><b/><sz val="11"/><name val="Calibri"/></font></fonts>'
                         '<fills count="2"><fill><patternFill patternType="none"/></fill><fill><patternFill patternType="gray125"/></fill></fills><borders count="1"><border/></borders>'
                         '<cellStyleXfs count="1"><xf/></cellStyleXfs><cellXfs count="2"><xf xfId="0"/><xf fontId="1" xfId="0" applyFont="1"/></cellXfs></styleSheet>',
        "xl/worksheets/sheet1.xml": sheet,
    }
    with zipfile.ZipFile(file, "w", zipfile.ZIP_DEFLATED) as z:
        for name, xml in parts.items():
            z.writestr(name, '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n' + xml)
