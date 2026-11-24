# © 2026 Mark Crisci. All rights reserved. Proprietary and confidential; see LICENSE.
"""Make a finished .docx plain: Times New Roman, black text, no shading, no colour.

The Word documents are built with python-docx, whose built-in template ships blue
headings, an accent-coloured rule under the title, and dozens of shaded table styles.
Setting colours in the builder does not reach all of those, so this rewrites the saved
file directly. Every builder calls plainify(path) as its last step.

    from lib.plain_docx import plainify
    doc.save(out); plainify(out)
"""
from __future__ import annotations

import re
import shutil
import zipfile
from pathlib import Path

FONT = "Times New Roman"
PARTS = ("word/styles.xml", "word/document.xml", "word/theme/theme1.xml",
         "word/numbering.xml", "word/header1.xml", "word/footer1.xml")


def _clean(name: str, xml: str) -> str:
    if name.endswith("theme1.xml"):
        xml = re.sub(r'(<a:(?:latin|ea|cs) typeface=")[^"]*(")', rf"\g<1>{FONT}\2", xml)
        return re.sub(r'<a:srgbClr val="[0-9A-Fa-f]{6}"', '<a:srgbClr val="000000"', xml)
    # numbering.xml keeps its own fonts: the bullet dot is a Symbol-font character, and
    # forcing Times New Roman onto it turns every bullet into an empty box
    if not name.endswith("numbering.xml"):
        xml = re.sub(r'<w:rFonts [^>]*/>',
                     f'<w:rFonts w:ascii="{FONT}" w:hAnsi="{FONT}" w:eastAsia="{FONT}" '
                     f'w:cs="{FONT}"/>', xml)
    xml = re.sub(r'<w:color [^>]*/>', '<w:color w:val="000000"/>', xml)
    xml = re.sub(r'<w:shd [^>]*/>', '', xml)                     # cell and text shading
    xml = re.sub(r'\s+w:theme(?:Color|Fill|Tint|Shade|FillTint|FillShade)="[^"]*"', '', xml)
    # the coloured rule python-docx draws under the Title style
    xml = re.sub(r'(<w:style [^>]*w:styleId="Title"[^>]*>.*?)<w:pBdr>.*?</w:pBdr>',
                 r"\1", xml, flags=re.S)
    return xml


NOTICE = ("© 2026 Mark Crisci. All rights reserved. Proprietary and confidential: no part of this work, including its methods, may be copied, distributed, presented or used without written permission.")


def _copyright_footer(path: Path, notice: str = NOTICE) -> None:
    """A footer line (by default the copyright and confidentiality notice) in every section, once."""
    from docx import Document
    from docx.shared import Pt
    doc = Document(path)
    changed = False
    for sec in doc.sections:
        if notice in "".join(par.text for par in sec.footer.paragraphs):
            continue
        par = sec.footer.paragraphs[0] if sec.footer.paragraphs else sec.footer.add_paragraph()
        run = par.add_run(notice)
        run.font.size = Pt(7)
        changed = True
    if changed:
        doc.save(path)


def plainify(path, notice: str | None = NOTICE) -> None:
    """Times New Roman, all black, no shading; footer `notice` (None: no footer line)."""
    path = Path(path)
    if notice:
        _copyright_footer(path, notice)
    tmp = path.with_suffix(".plain.tmp")
    with zipfile.ZipFile(path) as zin, zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as zout:
        for item in zin.infolist():
            data = zin.read(item.filename)
            if item.filename in PARTS:
                data = _clean(item.filename, data.decode("utf-8")).encode("utf-8")
            zout.writestr(item, data)
    shutil.move(str(tmp), str(path))
