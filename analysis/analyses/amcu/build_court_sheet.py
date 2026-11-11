# © 2026 Mark Crisci. All rights reserved. Proprietary and confidential; see LICENSE.
"""Build the court-outcome annotation sheet, the one job that is now worth Anna's time.

`C1` section 16 withdrew the "34 annulled" figure: my rule-based classifier and the pipeline's
regex `скасува|визнано недійсн|недійсним` agree on only 11 of the 41 rows they jointly flag
(Jaccard 0.27), and reading the text shows both are wrong in opposite directions. The verb
`скасовано` attaches to *a court's judgment*, not to AMCU's decision, so a keyword cannot say who
won. Deciding it needs a Ukrainian reader.

This is a far cheaper ask than the 75-row I.b specification sheet, which needs judgement about
procurement language. This needs only legal-outcome reading: 424 rows, one of four labels each.

The sheet is ordered so the disagreements come first. Both classifiers' current guesses are shown
so the annotator can confirm fast where they agree and arbitrate where they do not, and the
`agreement` column says which case each row is. Nothing is pre-filled in `label`.

Label definitions, as they should appear in the instructions:

  upheld    the court left AMCU's decision in force (the firm's claim was refused at the final
            instance shown, however the judgments below it were disposed of)
  annulled  AMCU's decision was set aside, in whole or in part
  remanded  sent back for fresh consideration; no final outcome yet
  closed    proceedings ended without a ruling on the merits (withdrawn, jurisdiction, time bar)
  unclear   the text does not say, or says something none of the above covers

The trap to flag in the instructions, with both real examples:

  "Скасовано рішення місцевого господарського суду ... і прийнято нове рішення: Про відмову у
   задоволенні позову"            -> the firm's claim is REFUSED, so AMCU's decision stands: upheld
  "Про скасування рішення господарського суду міста Києва, яким [firm] відмовлено у задоволенні
   позовних вимог"                -> the refusal is overturned, so the firm wins: annulled

Read-only, local. Writes one CSV and one instruction file.
"""
from __future__ import annotations

import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parents[2]))
from lib.paths import AMCU, DASU, DOCS, EDR, REF, ROOT  # noqa: E402


import re
from pathlib import Path

import pandas as pd

HERE = AMCU
REG = HERE / "amcu_decisions_court.csv"
OUT = HERE / "court_annotation_sheet.csv"
DOC = ROOT / "docs" / "annotation" / "COURT_ANNOTATION_RUBRIC.md"

ANNUL_REGEX = re.compile(r"скасува|визнано недійсн|недійсним", re.I)
LABELS = ("upheld", "annulled", "remanded", "closed", "unclear")


def main() -> None:
    d = pd.read_csv(REG, dtype=str)
    d["court_outcome"] = d["court_outcome"].fillna("")
    has = d[d["court_outcome"].str.strip() != ""].copy()
    print(f"register rows            : {len(d):,}")
    print(f"rows with court text     : {len(has):,}")

    has["regex_annulled"] = has["court_outcome"].str.contains(ANNUL_REGEX)
    has["rules_label"] = has["court_status"].fillna("unclear")
    has["rules_annulled"] = has["rules_label"].eq("annulled")

    def agreement(r: pd.Series) -> str:
        if r["rules_annulled"] and r["regex_annulled"]:
            return "1-both say annulled"
        if r["rules_annulled"] and not r["regex_annulled"]:
            return "2-only my rules say annulled"
        if r["regex_annulled"] and not r["rules_annulled"]:
            return "3-only the regex says annulled"
        return "4-neither says annulled"

    has["agreement"] = has.apply(agreement, axis=1)
    has["label"] = ""
    has["annotator_note"] = ""
    has["text_len"] = has["court_outcome"].str.len()

    cols = ["agreement", "label", "annotator_note", "rules_label", "regex_annulled",
            "decision_number", "decision_date", "body_norm", "code",
            "court_case", "court_name", "court_outcome", "text_len"]
    cols = [c for c in cols if c in has.columns]
    sheet = has.sort_values(["agreement", "text_len"], ascending=[True, False])[cols]
    sheet.to_csv(OUT, index=False, encoding="utf-8-sig")   # BOM so Excel reads Cyrillic

    print("\n=== sheet composition, disagreements first ===")
    for k, n in sheet["agreement"].value_counts().sort_index().items():
        print(f"  {k:<32} {n:>5}")
    print(f"\n  rows needing arbitration (groups 2 and 3) : "
          f"{int(sheet['agreement'].str.startswith(('2-', '3-')).sum()):>4}")
    print(f"  rows to confirm only (group 1)            : "
          f"{int(sheet['agreement'].str.startswith('1-').sum()):>4}")
    print(f"  bulk, expected not-annulled (group 4)     : "
          f"{int(sheet['agreement'].str.startswith('4-').sum()):>4}")
    print(f"\nwrote {OUT.name}  ({len(sheet):,} rows, UTF-8 with BOM for Excel)")

    DOC.parent.mkdir(parents=True, exist_ok=True)
    DOC.write_text(RUBRIC.format(
        n=len(sheet),
        n_arb=int(sheet["agreement"].str.startswith(("2-", "3-")).sum()),
        n_both=int(sheet["agreement"].str.startswith("1-").sum()),
        n_rest=int(sheet["agreement"].str.startswith("4-").sum()),
    ), encoding="utf-8")
    print(f"wrote {DOC}")


RUBRIC = """# Court-outcome annotation: {n} rows, four labels

**For:** a Ukrainian reader (Anna, or a hired native speaker).
**Sheet:** `data/amcu/court_annotation_sheet.csv`, UTF-8 with BOM, opens directly in Excel.
**Time:** most rows are one line of text. The {n_arb} rows in groups 2 and 3 are the ones that
matter; groups 1 and 4 are confirmation passes and can be sampled rather than read in full.

## Why this is being asked

The AMCU register records, for some decisions, what happened when the sanctioned firm challenged
them in court. We need to know whether AMCU's decision **survived**, because a decision that was
annulled should not be counted as a confirmed violation in the model's labels.

Two automatic classifiers were tried. They agree on only 11 of the 41 rows they jointly flag as
annulments. Both key off the verb `скасовано`, and that is the problem: it attaches to **a
court's judgment**, not to AMCU's decision, so it cannot tell you who won.

## The two labels to fill in

Fill in `label` with exactly one of:

| Label | Meaning |
|---|---|
| `upheld` | the court left AMCU's decision in force (the firm's claim was refused at the final instance shown) |
| `annulled` | AMCU's decision was set aside, wholly or partly |
| `remanded` | sent back for fresh consideration; no final outcome yet |
| `closed` | proceedings ended without a ruling on the merits (withdrawn, jurisdiction, time bar) |
| `unclear` | the text does not say, or says something none of the above covers |

Use `annotator_note` for anything ambiguous. A note saying "cannot tell from this text" is a
useful answer, not a failure.

## The trap, with real rows from this sheet

Both of these contain `скасовано`. They have **opposite** answers.

> `Скасовано рішення місцевого господарського суду ... і прийнято нове рішення: Про відмову у
> задоволенні позову`

The local court's judgment is set aside and replaced by one **refusing the firm's claim**. The
firm loses, so AMCU's decision stands: **`upheld`**.

> `Про скасування рішення господарського суду міста Києва, яким [firm] відмовлено у задоволенні
> позовних вимог`

The judgment being set aside is the one that **refused the firm**. Overturning it means the firm
wins: **`annulled`**.

The deciding phrase is the final disposition (`відмова у задоволенні позову` and similar), not the
presence of `скасовано`. Where several instances are described, label the **last** one.

## What the columns mean

| Column | |
|---|---|
| `agreement` | which classifier flagged this row; sorted so disagreements come first |
| `rules_label` | what the rule-based classifier guessed |
| `regex_annulled` | whether the pipeline's regex matched |
| `court_outcome` | the text to read |
| `court_case`, `court_name` | identifiers, for context only |
| `code` | the firm's EDRPOU or RNOKPP. **Do not record anything about the firm beyond this.** |

## Suggested order

1. **Groups 2 and 3 ({n_arb} rows).** The classifiers disagree here; these decide the count.
2. **Group 1 ({n_both} rows).** Both call it annulled. Confirm.
3. **Group 4 ({n_rest} rows).** Neither flags it. Sample 50 and tell us the error rate; if it is
   near zero we accept the rest, and if not we come back for a full pass.

## One thing to know before starting

The court field is **mutable**. 78 of these records changed in the two weeks to 2026-10-12: 49
gained an outcome they did not previously have and 29 had their text revised. So this is a
snapshot, and the labels will need refreshing before publication rather than being done once.
"""


if __name__ == "__main__":
    main()
