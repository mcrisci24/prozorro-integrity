# © 2026 Mark Crisci. All rights reserved. Proprietary and confidential; see LICENSE.
"""Classify the court outcome recorded against each AMCU decision.

The register stores the court result as free Ukrainian text. The question that matters for
using these decisions as labels is whether the sanction survived judicial challenge.

Categories
  upheld     the firm's claim was refused, or the Committee's / lower court's decision was
             left unchanged. The sanction stands.
  annulled   the decision was set aside, cancelled, or the firm's claim was granted.
  remanded   sent back for fresh consideration; the outcome is not yet settled.
  closed     proceedings terminated or the claim left without consideration; no merits ruling.
  unclear    text present but not confidently classifiable.

Ordering matters: annulment and remand wording is checked before the generic "left unchanged"
phrases, because a single row can contain several numbered clauses.
"""
from __future__ import annotations

import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parents[2]))
from lib.paths import AMCU, DASU, EDR, REF, DOCS  # noqa: E402


import re
from pathlib import Path

import pandas as pd

HERE = AMCU
# Checked in order; first hit wins.
# Ukrainian morphology notes for the patterns below:
#   відмов- covers відмова / відмову / відмовлено / відмовити
#   [ву] because both "у задоволенні" and "в задоволенні" occur
#   задоволен- covers both the verb (задоволено) and noun (задоволення) forms, and the
#   noun form inverts the word order ("про задоволення позову" vs "позов задоволено")
NEG = r"(?<!не\s)"          # guard: "не задоволено" is a refusal, not a grant

RULES: list[tuple[str, str]] = [
    # --- annulled: decision set aside, or the firm won. Checked first. ---
    ("annulled", r"скасова"),                                    # скасовано / скасувати
    ("annulled", r"визна(нн|но|ти)\w*\s+недійсн"),               # declared invalid, verb or noun
    ("annulled", r"задоволенн\w*\s+позов\w*\s+повністю"),        # claim granted in full
    ("annulled", r"про\s+задоволенн\w*\s+позов"),                # "про задоволення позову"
    ("annulled", r"позов\w*\s+задоволено"),                      # "позов задоволено"
    # "позов ТОВ «X» задоволено": the claimant's name sits between the two words. The
    # negative lookahead keeps this off "у задоволенні позову ... відмовлено".
    ("annulled", r"позов\w*\s+(?![^.]{0,80}відмов)[^.]{0,80}задоволено"),
    ("annulled", r"апеляційн\w*\s+скарг\w*\s+(позивача|суб)\w*\s+задоволено"),
    # --- remanded ---
    ("remanded", r"нов\w*\s+розгляд"),
    ("remanded", r"направлен\w*\s+на\s+(новий\s+)?розгляд"),
    # --- closed without a ruling on the merits ---
    ("closed",   r"провадження\s+(у\s+справі\s+)?(закрито|припинено)"),
    ("closed",   r"закритт\w*\s+(касаційного\s+)?провадження"),   # noun form
    ("closed",   r"закрито\s+(касаційне\s+)?провадження"),
    ("closed",   r"скарг\w*.{0,40}не\s+приймати"),
    ("closed",   r"залишено\s+без\s+розгляду"),
    # --- upheld: the firm lost ---
    ("upheld",   r"відмов\w*\s+[ву]\s+задоволенн"),              # refusal to grant the claim
    ("upheld",   r"[ву]\s+задоволенн\w*\s+позов\w*.{0,80}відмов"),
    ("upheld",   r"[ву]\s+позовних\s+вимогах\s+відмов"),
    ("upheld",   r"позов\w*.{0,40}відмовлено"),
    ("upheld",   r"залишено\s+рішення\s+органу\s+комітету\s+без\s+змін"),
    ("upheld",   r"без\s+змін.{0,80}без\s+задоволення"),
    ("upheld",   r"скарг\w*.{0,60}без\s+задоволення"),
    ("upheld",   r"постанову\s+суду\s*-?\s*без\s+змін"),
]
COMPILED = [(label, re.compile(p, re.IGNORECASE | re.UNICODE)) for label, p in RULES]


def classify(text) -> str:
    if pd.isna(text) or not str(text).strip():
        return "none"
    s = re.sub(r"\s+", " ", str(text)).strip().lower().replace("ʼ", "'").replace("’", "'")
    for label, rx in COMPILED:
        if rx.search(s):
            return label
    return "unclear"


def main() -> None:
    df = pd.read_csv(HERE / "amcu_decisions.csv", dtype=str)
    df["court_status"] = df["court_outcome"].map(classify)

    has = df["court_status"] != "none"
    print(f"decision x firm rows            : {len(df):,}")
    print(f"  with a court outcome recorded : {has.sum():,} ({has.mean():.1%})")
    print(f"  distinct firms with one       : {df.loc[has, 'code'].nunique():,}\n")

    print("court status among rows that have one:")
    vc = df.loc[has, "court_status"].value_counts()
    for k, n in vc.items():
        print(f"  {k:<10}{n:>6,}  ({n/has.sum():6.1%})")

    unclear = df[df["court_status"] == "unclear"]
    if len(unclear):
        print(f"\nunclassified examples ({len(unclear)}), first 6:")
        for t in unclear["court_outcome"].dropna().unique()[:6]:
            print(f"  - {re.sub(r'\\s+', ' ', str(t))[:130]}")

    ann = df[df["court_status"] == "annulled"]
    print(f"\nannulled: {len(ann):,} rows, {ann['code'].nunique():,} distinct firms")
    print("These are firms whose sanction did NOT survive challenge. Treating them as")
    print("positives mislabels them; treating them as negatives is also wrong, since the")
    print("conduct was found and then set aside, often on procedure.")

    out = HERE / "amcu_decisions_court.csv"
    df.to_csv(out, index=False, encoding="utf-8")
    print(f"\nwrote {out}")


if __name__ == "__main__":
    main()
