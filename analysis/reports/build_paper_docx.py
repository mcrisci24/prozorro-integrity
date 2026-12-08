# © 2026 Mark Crisci. All rights reserved. Proprietary and confidential; see LICENSE.
"""Build the paper manuscript (.docx) from its Markdown source.

    py -3.12 analysis/reports/build_paper_docx.py deliverables/paper/v1_2026-12-01/manuscript_v1.md

The source is the file the authors edit. Supported: a front-matter block (title, authors, status); # and ## headings;
paragraphs with **bold**, *italic* and `code`; "- " bullets and "1. " numbered items; a "Table N. caption" line
followed by a pipe table and an optional "Notes: ..." paragraph, which become a real Word table with its caption and
notes; ![Figure N. caption](relative/path.png) images with the caption below. References get a hanging indent.
Output sits next to the source with the same stem; plain style (Times New Roman, black, no shading), no
proprietary footer, page numbers centered at the foot.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

from docx import Document
from docx.enum.section import WD_ORIENT, WD_SECTION
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from lib.plain_docx import plainify  # noqa: E402

INLINE = re.compile(r"(\*\*[^*]+\*\*|\*[^*]+\*|`[^`]+`)")


def add_runs(par, text, size=None, bold=False, italic=False):
    for part in INLINE.split(text):
        if not part:
            continue
        if part.startswith("**") and part.endswith("**"):
            r = par.add_run(part[2:-2]); r.bold = True; r.italic = italic
        elif part.startswith("*") and part.endswith("*") and len(part) > 2:
            r = par.add_run(part[1:-1]); r.italic = True; r.bold = bold
        elif part.startswith("`") and part.endswith("`"):
            r = par.add_run(part[1:-1]); r.bold = bold; r.italic = italic
        else:
            r = par.add_run(part); r.bold = bold; r.italic = italic
        if size:
            r.font.size = Pt(size)
    return par


def border(cell, top=None, bottom=None):
    tcPr = cell._tc.get_or_add_tcPr()
    b = OxmlElement("w:tcBorders")
    for edge, val in (("top", top), ("bottom", bottom)):
        if val:
            e = OxmlElement(f"w:{edge}")
            e.set(qn("w:val"), "single"); e.set(qn("w:sz"), str(val)); e.set(qn("w:color"), "000000")
            b.append(e)
    tcPr.append(b)


def page_number(section):
    par = section.footer.paragraphs[0]
    par.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = par.add_run()
    for kind, text in (("begin", None), (None, "PAGE"), ("end", None)):
        if kind:
            f = OxmlElement("w:fldChar"); f.set(qn("w:fldCharType"), kind); run._r.append(f)
        else:
            t = OxmlElement("w:instrText"); t.set(qn("xml:space"), "preserve"); t.text = text; run._r.append(t)


def cells(line):
    return [c.strip() for c in line.strip().strip("|").split("|")]


def build(src: Path) -> Path:
    text = src.read_text(encoding="utf-8")
    meta = {}
    if text.startswith("---"):
        head, text = text[3:].split("---", 1)
        for line in head.strip().splitlines():
            k, v = line.split(":", 1)
            meta[k.strip()] = v.strip().strip('"')
    doc = Document()
    st = doc.styles["Normal"]
    st.font.name = "Times New Roman"; st.font.size = Pt(12)
    st.paragraph_format.line_spacing = 1.5
    st.paragraph_format.space_after = Pt(6)
    for name, size in (("Heading 1", 14), ("Heading 2", 12), ("Title", 18)):
        doc.styles[name].font.size = Pt(size); doc.styles[name].font.bold = True
    for sec in doc.sections:
        sec.left_margin = sec.right_margin = Inches(1); sec.top_margin = sec.bottom_margin = Inches(1)
        page_number(sec)

    if meta.get("title"):
        t = doc.add_paragraph(style="Title"); add_runs(t, meta["title"]); t.alignment = WD_ALIGN_PARAGRAPH.CENTER
    for key, italic in (("authors", False), ("status", True)):
        if meta.get(key):
            p = doc.add_paragraph(); add_runs(p, meta[key], italic=italic); p.alignment = WD_ALIGN_PARAGRAPH.CENTER

    lines = text.splitlines()
    i, in_refs, buf, section = 0, False, [], ""
    indented = meta.get("paragraphs", "").lower() == "indented"   # APA body text: 0.5 in first-line indent, no space between

    def flush():
        nonlocal buf, section
        if buf:
            p = doc.add_paragraph()
            add_runs(p, " ".join(x.strip() for x in buf))
            if in_refs:
                p.paragraph_format.left_indent = Inches(0.5); p.paragraph_format.first_line_indent = Inches(-0.5)
                p.paragraph_format.line_spacing = 1.15
            elif indented:
                p.paragraph_format.space_after = Pt(0)
                keywords = buf[0].startswith("**Keywords")
                if not (section.lower() == "abstract" and not keywords):   # the abstract itself is flush left
                    p.paragraph_format.first_line_indent = Inches(0.5)
                if section.lower() == "abstract" and keywords:
                    # journal style: the text may begin after the keywords with no heading, so the abstract ends here
                    p.paragraph_format.space_after = Pt(18)
                    section = ""
            buf = []

    while i < len(lines):
        line = lines[i]
        s = line.strip()
        if not s:
            flush(); i += 1; continue
        if s.startswith("# ") or s.startswith("## "):
            flush()
            lvl = 1 if s.startswith("# ") else 2
            title = s[2:] if lvl == 1 else s[3:]
            doc.add_heading(title, level=lvl)
            in_refs = title.strip().lower() == "references"
            section = title.strip()
            i += 1; continue
        if s.startswith("!["):
            flush()
            m = re.match(r"!\[(.*)\]\((.*)\)", s)
            cap, path = m.group(1), m.group(2)
            pic = doc.add_paragraph(); pic.alignment = WD_ALIGN_PARAGRAPH.CENTER
            pic.add_run().add_picture(str(src.parent / path), width=Inches(float(meta.get("figure_width", 6.3))))
            c = doc.add_paragraph(); c.paragraph_format.line_spacing = 1.0
            lab, _, rest = cap.partition(". ")
            r = c.add_run(lab + ". "); r.bold = True; r.font.size = Pt(10)
            add_runs(c, rest, size=10)
            i += 1; continue
        captioned = re.match(r"^Table [A-Z]?\d+\.", s) and i + 2 < len(lines) and lines[i + 2].strip().startswith("|")
        bare = s.startswith("|") and i + 1 < len(lines) and re.match(r"^\|[\s:|-]+\|$", lines[i + 1].strip())
        if captioned or bare:
            flush()
            cap_line = s if captioned else None
            i += 2 if captioned else 0
            rows = []
            while i < len(lines) and lines[i].strip().startswith("|"):
                if not re.match(r"^\|[\s:|-]+\|$", lines[i].strip()):
                    rows.append(cells(lines[i]))
                i += 1
            ncol = len(rows[0])
            wide = ncol >= 8                       # too many columns for portrait: give the table a landscape page
            if wide:
                prev = doc.sections[-1]
                sec = doc.add_section(WD_SECTION.NEW_PAGE)
                sec.orientation = WD_ORIENT.LANDSCAPE
                sec.page_width, sec.page_height = prev.page_height, prev.page_width
            if cap_line:
                c = doc.add_paragraph(); c.paragraph_format.keep_with_next = True; c.paragraph_format.line_spacing = 1.0
                lab, _, rest = cap_line.partition(". ")
                r = c.add_run(lab + ". "); r.bold = True
                add_runs(c, rest)
            tab = doc.add_table(rows=len(rows), cols=ncol)
            tab.alignment = WD_TABLE_ALIGNMENT.CENTER
            tab.autofit = False
            total = 9.0 if wide else 6.5
            # width follows content: the longest cell in each column, capped so no column swallows the page
            def _w(ci):
                vals = [r[ci] if ci < len(r) else "" for r in rows]
                rng = re.compile(r"^[−\-+]?[\d.,]+ (to|/) [−\-+]?[\d.,]+$")          # "20.4 to 27.0", "33,572 / 32,922" stay on one line
                token = max((len(v) if rng.match(v) else max((len(t) for t in v.split()), default=1)
                             for v in vals), default=1)                              # neither a number nor a header word breaks
                body = vals[1:] or vals                                              # a long header wraps; it should not widen a numeric column
                return max(token + 4, min(max(len(v) for v in body), 40)) + 2
            weight = [_w(ci) for ci in range(ncol)]
            widths = [total * wgt / sum(weight) for wgt in weight]
            floor = 0.45                          # inches: room for "R10" or "C31" plus cell margins
            short = [w < floor for w in widths]
            spare = total - floor * sum(short)
            rest = sum(w for w, s_ in zip(widths, short) if not s_)
            widths = [floor if s_ else w * spare / rest for w, s_ in zip(widths, short)]
            grid = tab._tbl.tblGrid.findall(qn("w:gridCol"))
            for ci, wdt in enumerate(widths):
                grid[ci].set(qn("w:w"), str(int(wdt * 1440)))      # Word lays out from the grid, in twentieths of a point
                for cell in tab.columns[ci].cells:
                    cell.width = Inches(wdt)
            for ri, row in enumerate(rows):
                trpr = tab.rows[ri]._tr.get_or_add_trPr()
                trpr.append(OxmlElement("w:cantSplit"))          # a row never breaks across pages
                if ri == 0:
                    trpr.append(OxmlElement("w:tblHeader"))      # the header repeats if the table runs onto a new page
                for ci in range(ncol):
                    cell = tab.cell(ri, ci)
                    p = cell.paragraphs[0]; p.paragraph_format.line_spacing = 1.0; p.paragraph_format.space_after = Pt(0)
                    p.paragraph_format.keep_with_next = ri < len(rows) - 1   # a table that fits on a page stays on one page
                    add_runs(p, row[ci] if ci < len(row) else "", size=9, bold=(ri == 0))
                    val = row[ci] if ci < len(row) else ""
                    if ci > 0 and ri > 0 and re.match(r"^[−\-+]?\d[\d.,%]*( \([\d.,% ]+\))?$", val):
                        p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
                    border(cell, top=8 if ri == 0 else None, bottom=8 if ri in (0, len(rows) - 1) else None)
            while i < len(lines) and not lines[i].strip():
                i += 1
            while i < len(lines) and lines[i].strip().startswith(("Notes:", "Source:")):   # every note line, not only the first
                n = doc.add_paragraph(); n.paragraph_format.line_spacing = 1.0
                add_runs(n, lines[i].strip(), size=9)
                i += 1
                while i < len(lines) and not lines[i].strip():
                    i += 1
            if wide:                              # back to portrait for the text that follows
                land = doc.sections[-1]
                sec = doc.add_section(WD_SECTION.NEW_PAGE)
                sec.orientation = WD_ORIENT.PORTRAIT
                sec.page_width, sec.page_height = land.page_height, land.page_width
            else:
                doc.add_paragraph()
            continue
        m = re.match(r"^(\d+)\. (.*)", s)
        if s.startswith("- ") or m:
            flush()
            p = doc.add_paragraph(style="List Bullet" if s.startswith("- ") else "List Number")
            add_runs(p, s[2:] if s.startswith("- ") else m.group(2))
            i += 1; continue
        buf.append(s); i += 1
    flush()
    out = src.with_suffix(".docx")
    doc.core_properties.author = "Mark Crisci"
    doc.core_properties.title = meta.get("title", "")
    doc.save(out)
    plainify(out, notice=None)
    return out


if __name__ == "__main__":
    for a in sys.argv[1:]:
        print("wrote", build(Path(a)))
