# © 2026 Mark Crisci. All rights reserved. Proprietary and confidential; see LICENSE.
"""Word version of the methods document, deliverables/Methods_and_Model_Performance.md.

The markdown is the source of truth; this only formats it: headings, paragraphs, numbered
and bulleted lists, pipe tables, bold, italic and code spans. plainify() then makes it plain
Times New Roman, all black, with the copyright footer.

    py -3.12 analysis/run.py build_methods_docx
"""
from __future__ import annotations

import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parents[1]))
from lib.plain_docx import plainify  # noqa: E402
from lib.paths import DELIV  # noqa: E402

import re
from pathlib import Path

from docx import Document
from docx.shared import Inches, Pt

SRC = DELIV / "Methods_and_Model_Performance.md"
OUT = DELIV / "Methods_and_Model_Performance.docx"


def runs(p, text: str, size=None, bold=False):
    for part in re.split(r"(\*\*[^*]+\*\*|\*[^*]+\*|`[^`]+`)", text):
        if not part:
            continue
        if part.startswith("**"):
            r = p.add_run(part[2:-2]); r.bold = True
        elif part.startswith("*"):
            r = p.add_run(part[1:-1]); r.italic = True
        elif part.startswith("`"):
            r = p.add_run(part[1:-1])
        else:
            r = p.add_run(part)
        if bold:
            r.bold = True
        if size:
            r.font.size = Pt(size)


def cells(line: str) -> list[str]:
    return [c.strip() for c in line.strip().strip("|").split("|")]


def build(src: Path = None, out: Path = None) -> None:
    src, out = src or SRC, out or OUT
    doc = Document()
    sec = doc.sections[0]
    sec.left_margin = sec.right_margin = Inches(0.9)
    n = doc.styles["Normal"]
    n.font.name, n.font.size = "Times New Roman", Pt(11)
    n.paragraph_format.space_after = Pt(6)
    lines = src.read_text(encoding="utf-8").splitlines()
    i = 0
    while i < len(lines):
        s = lines[i].rstrip()
        if s.startswith("|"):
            block = []
            while i < len(lines) and lines[i].strip().startswith("|"):
                block.append(lines[i]); i += 1
            rows = [cells(b) for b in block if not re.match(r"^\s*\|[\s\-:|]+\|\s*$", b)]
            t = doc.add_table(rows=len(rows), cols=max(len(r) for r in rows))
            t.style = "Table Grid"
            for ri, r in enumerate(rows):
                for ci, v in enumerate(r):
                    par = t.cell(ri, ci).paragraphs[0]
                    runs(par, v, size=9.5, bold=(ri == 0))
            doc.add_paragraph()
            continue
        if not s or s == "---":
            pass
        elif s.startswith("# "):
            doc.add_heading(s[2:], level=0)
        elif s.startswith("## "):
            doc.add_heading(s[3:], level=1)
        elif s.startswith("### "):
            doc.add_heading(s[4:], level=2)
        elif re.match(r"^\d+\. ", s):
            runs(doc.add_paragraph(style="List Number"), re.sub(r"^\d+\. ", "", s))
        elif s.startswith("- "):
            runs(doc.add_paragraph(style="List Bullet"), s[2:])
        elif re.match(r"^\s{2,}- ", s):
            runs(doc.add_paragraph(style="List Bullet 2"), s.strip()[2:])           # nested bullet
        elif s.startswith("  ") and doc.paragraphs and doc.paragraphs[-1].style.name.startswith("List"):
            runs(doc.paragraphs[-1], " " + s.strip())          # continuation of a list item
        else:
            # a wrapped paragraph: join lines until a blank or a structural line
            text = s.strip()
            while i + 1 < len(lines):
                nxt = lines[i + 1].rstrip()
                if not nxt.strip() or re.match(r"^(#|- |\d+\. |\||---$|  )", nxt):
                    break
                text += " " + nxt.strip()
                i += 1
            runs(doc.add_paragraph(), text)
        i += 1
    out.parent.mkdir(parents=True, exist_ok=True)
    doc.save(out)
    plainify(out)   # black Times New Roman, no shading, copyright footer
    print(f"wrote {out}")


if __name__ == "__main__":
    build()
