# © 2026 Mark Crisci. All rights reserved. Proprietary and confidential; see LICENSE.
"""Generate knittable .Rmd files from the markdown write-ups, with Cyrillic intact.

Why this exists. The write-ups were being copied into RStudio by hand, and the copy was
destroying every Ukrainian name on the way. The damage is specific and diagnosable:
each byte lost its high bit. Х is U+0425, which is D0 A5 in UTF-8; the pasted file
contained 50 25, that is "P%". D0 & 0x7F = 0x50, A5 & 0x7F = 0x25. Hence pages of P
followed by punctuation where the names should be.

That is not a knitr problem and no knit setting fixes it, because the source arrived
already broken. The only reliable fix is to stop copying and generate the .Rmd from the
markdown on disk, which is correct UTF-8. Verified: ownership_network.html carries
289,447 Cyrillic characters with no damage, so the pipeline itself was never the issue.

Three further guards, because this failure is silent and easy to reintroduce:

  * the output is written with a UTF-8 BOM, so RStudio cannot guess the encoding wrongly
  * every generated file is re-read and checked for the stripped-high-bit signature
  * the Cyrillic character count in source and output must match exactly

    py -3.12 analysis/run.py build_rmd
    py -3.12 analysis/run.py build_rmd --check     verify, write nothing
"""
from __future__ import annotations

import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parents[2]))
from lib.paths import DELIV, DOCS  # noqa: E402

import argparse
import datetime
import re

CYRILLIC = re.compile(r"[Ѐ-ӿ]")
# UTF-8 Cyrillic is D0/D1 followed by 80-BF. Strip the high bit and that becomes
# 0x50/0x51 ("P"/"Q") followed by 0x00-0x3F. Requiring a run of two AND at least one
# control character is what stops this firing on the base64 blobs in pandoc's embedded
# CSS, which also produce [PQ][0-9+/] pairs but never a control byte.
STRIPPED = re.compile(r"(?:[PQ][\x00-\x3f]){2,}")
CONTROL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f]")


def damaged(text: str) -> list[str]:
    """Runs that are genuinely high-bit-stripped Cyrillic, not base64 lookalikes."""
    return [m for m in STRIPPED.findall(text) if CONTROL.search(m)]


AUTHOR = "Mark Crisci"

# (source markdown in docs/cartel, output .Rmd in deliverables, document title)
JOBS = [
    ("C9_data_provenance.md",
     "Matt v Mark Compared Shared Ownership Results.Rmd",
     "Shared Ownership: Matt vs Mark, and Where the Numbers Differ"),
    ("C5_professor_questions.md",
     "Questions and Answers.Rmd",
     "The Professor's Questions, Answered"),
    ("C7_what_is_corruption.md",
     "What Is Corruption.Rmd",
     "What the Corruption Labels Actually Mean"),
]

HEADER = """---
title: "{title}"
author: "{author}"
date: "{date}"
output:
  html_document:
    toc: true
    toc_depth: 3
    df_print: kable
    theme: null
    highlight: null
    css: plain.css
---

```{{r setup, include=FALSE}}
knitr::opts_chunk$set(echo = FALSE)
# Ukrainian names must survive the knit. If this file is ever edited by pasting
# text in rather than regenerating it, the names silently become runs of "P".
# Regenerate instead:  py -3.12 analysis/run.py build_rmd
```

"""


def strip_front_matter(md: str) -> str:
    """Drop a leading H1 so the YAML title is not duplicated in the body."""
    lines = md.split("\n")
    out, dropped = [], False
    for ln in lines:
        if not dropped and ln.startswith("# "):
            dropped = True
            continue
        out.append(ln)
    return "\n".join(out).lstrip("\n")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--check", action="store_true",
                    help="verify existing files, write nothing")
    args = ap.parse_args()

    today = datetime.date.today().isoformat()
    bad = 0

    for src_name, out_name, title in JOBS:
        src = DOCS / src_name
        out = DELIV / out_name
        if not src.exists():
            print(f"  SKIP {out_name}: {src_name} not found")
            continue

        md = src.read_text(encoding="utf-8")
        want = len(CYRILLIC.findall(md))

        if args.check:
            if not out.exists():
                print(f"  {out_name:<52} not built")
                bad += 1
                continue
            txt = out.read_text(encoding="utf-8-sig")
            got = len(CYRILLIC.findall(txt))
            hits = damaged(txt)
            ok = got == want and not hits
            print(f"  {out_name:<52}{'OK' if ok else 'DAMAGED':>9}"
                  f"  cyrillic {got}/{want}"
                  + (f"  {len(hits)} stripped runs" if hits else ""))
            bad += not ok
            # the knitted output, if it has been rendered
            hp = out.with_suffix(".html")
            if not hp.exists():
                hp = DELIV / (out.stem.replace(" ", "-") + ".html")
            if hp.exists():
                ht = hp.read_text(encoding="utf-8", errors="replace")
                hg, hh = len(CYRILLIC.findall(ht)), damaged(ht)
                hok = hg == want and not hh
                print(f"    -> {hp.name:<48}{'OK' if hok else 'DAMAGED':>9}"
                      f"  cyrillic {hg}/{want}")
                bad += not hok
            continue

        body = HEADER.format(title=title, author=AUTHOR, date=today) + \
            strip_front_matter(md)
        # BOM so RStudio cannot guess the encoding wrongly on Windows
        out.write_text(body, encoding="utf-8-sig")

        # read it back and prove nothing was lost
        back = out.read_text(encoding="utf-8-sig")
        got = len(CYRILLIC.findall(back))
        hits = damaged(back)
        if got != want:
            print(f"  FAIL {out_name}: {got} Cyrillic chars written, {want} expected")
            bad += 1
        elif hits:
            print(f"  FAIL {out_name}: {len(hits)} stripped-high-bit runs, "
                  f"first: {hits[0]!r}")
            bad += 1
        else:
            print(f"  wrote {out_name:<50} {len(back):>7,} chars, "
                  f"{got:,} Cyrillic verified")

    if bad:
        print(f"\n{bad} file(s) failed the encoding check")
        raise SystemExit(1)
    print("\nAll files carry their Cyrillic intact.")
    print("Knit from RStudio as usual, or:  "
          'Rscript -e \'rmarkdown::render("deliverables/<file>.Rmd")\'')


if __name__ == "__main__":
    main()
