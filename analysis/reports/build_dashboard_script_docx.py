# © 2026 Mark Crisci. All rights reserved. Proprietary and confidential; see LICENSE.
"""Word version of the dashboard video script, deliverables/Dashboard_Video_Script.md.

The markdown is the source; this only formats it for reading while recording: headings,
numbered and bulleted lists, on-screen directions in italics, spoken lines as plain text.

    py -3.12 analysis/run.py build_dashboard_script_docx
"""
from __future__ import annotations

import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parents[1]))
from lib.plain_docx import plainify  # noqa: E402
from lib.paths import DELIV  # noqa: E402

import re

from docx import Document
from docx.shared import Pt

SRC = DELIV / "Dashboard_Video_Script.md"
OUT = DELIV / "Dashboard_Video_Script.docx"


def runs(p, text: str):
    """Inline **bold**, *italic* and `code`."""
    for part in re.split(r"(\*\*[^*]+\*\*|\*[^*]+\*|`[^`]+`)", text):
        if not part:
            continue
        if part.startswith("**"):
            p.add_run(part[2:-2]).bold = True
        elif part.startswith("*"):
            p.add_run(part[1:-1]).italic = True
        elif part.startswith("`"):
            p.add_run(part[1:-1])
        else:
            p.add_run(part)


def build() -> None:
    doc = Document()
    n = doc.styles["Normal"]
    n.font.name, n.font.size = "Times New Roman", Pt(12)
    n.paragraph_format.space_after = Pt(6)
    for line in SRC.read_text(encoding="utf-8").splitlines():
        s = line.rstrip()
        if not s or s == "---":
            continue
        if s.startswith("# "):
            doc.add_heading(s[2:], level=0)
        elif s.startswith("## "):
            doc.add_heading(s[3:], level=1)
        elif re.match(r"^\d+\. ", s):
            runs(doc.add_paragraph(style="List Number"), re.sub(r"^\d+\. ", "", s))
        elif s.startswith("- "):
            runs(doc.add_paragraph(style="List Bullet"), s[2:])
        else:
            p = doc.add_paragraph()
            runs(p, s)
            if s.startswith("*[") and s.endswith("]*"):
                p.paragraph_format.left_indent = Pt(18)   # directions set in from the spoken text
    OUT.parent.mkdir(parents=True, exist_ok=True)
    doc.save(OUT)
    plainify(OUT)   # black Times New Roman, no shading
    print(f"wrote {OUT}")


if __name__ == "__main__":
    build()
