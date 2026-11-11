# © 2026 Mark Crisci. All rights reserved. Proprietary and confidential; see LICENSE.
"""Build the Word template every document uses: Times New Roman, all black, no colour.

Pandoc's default Word template colours headings blue, uses Calibri and Cambria, and
shades table headers. Mark asked for plain documents: one typeface, black text,
nothing decorative. This rewrites every style in the default template to that, and the
.Rmd files point at the result with `reference_docx`.

    py -3.12 analysis/analyses/reports/make_plain_template.py
    -> deliverables/plain_reference.docx
"""
from __future__ import annotations

import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parents[2]))
from lib.paths import DELIV  # noqa: E402

import re
import shutil
import zipfile

FONT = "Times New Roman"
SIZES = {"Title": 32, "Subtitle": 26, "Heading1": 28, "Heading2": 26,
         "Heading3": 24, "Heading4": 24}          # half-points: 32 = 16pt


def plain(xml: str) -> str:
    # every font reference, theme or explicit, becomes Times New Roman
    xml = re.sub(r'<w:rFonts [^>]*/>',
                 f'<w:rFonts w:ascii="{FONT}" w:hAnsi="{FONT}" w:eastAsia="{FONT}" '
                 f'w:cs="{FONT}"/>', xml)
    # every colour becomes black; theme colour attributes are dropped
    xml = re.sub(r'<w:color [^>]*/>', '<w:color w:val="000000"/>', xml)
    # no shading or borders on table header rows
    xml = re.sub(r'<w:shd [^>]*/>', '', xml)
    return xml


def main() -> None:
    src = DELIV / "default_ref.docx"
    out = DELIV / "plain_reference.docx"
    tmp = DELIV / "_ref_tmp.docx"
    shutil.copy(src, tmp)
    with zipfile.ZipFile(tmp) as zin, zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as zout:
        for item in zin.infolist():
            data = zin.read(item.filename)
            if item.filename in ("word/styles.xml", "word/theme/theme1.xml",
                                 "word/document.xml"):
                xml = data.decode("utf-8")
                if item.filename == "word/theme/theme1.xml":
                    # theme fonts too, so nothing falls back to Calibri or Cambria
                    xml = re.sub(r'(<a:latin typeface=")[^"]*(")', rf'\g<1>{FONT}\2', xml)
                    xml = re.sub(r'<a:srgbClr val="[0-9A-Fa-f]{6}"/>',
                                 '<a:srgbClr val="000000"/>', xml)
                else:
                    xml = plain(xml)
                    if item.filename == "word/styles.xml":
                        # headings: bold black, modest sizes, no italics
                        for sid, half in SIZES.items():
                            xml = re.sub(
                                rf'(<w:style [^>]*w:styleId="{sid}"[^>]*>.*?<w:rPr>)(.*?)(</w:rPr>)',
                                lambda m: m.group(1) + re.sub(
                                    r'<w:(sz|szCs|i|iCs) [^>]*/>|<w:(i|iCs)/>', '',
                                    m.group(2))
                                + f'<w:sz w:val="{half}"/><w:szCs w:val="{half}"/><w:b/>'
                                + m.group(3), xml, flags=re.S)
                data = xml.encode("utf-8")
            zout.writestr(item, data)
    tmp.unlink()
    print(f"wrote {out}")


if __name__ == "__main__":
    main()
