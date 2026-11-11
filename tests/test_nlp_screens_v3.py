# © 2026 Mark Crisci. All rights reserved. Proprietary and confidential; see LICENSE.
"""Tests for the corrected NLP screens.

Run with the GLOBAL interpreter, not the project venv:

    py -3.12 tests\\test_nlp_screens_v3.py

Windows Application Control blocks the freshly-downloaded pandas DLLs inside
`.venv`, while the pre-existing global install is permitted. See
docs/PROJECT_STATE.md.
"""

from __future__ import annotations

import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1] / "Prozorro-Research-Project" / "prozorro prototype language"
sys.path.insert(0, str(REPO))

import pandas as pd  # noqa: E402

import nlp_screens as v1  # noqa: E402
import nlp_screens_v3 as v3  # noqa: E402


def _frame(*texts: str) -> pd.DataFrame:
    return pd.DataFrame({"all_text": list(texts)})


# --- Screen I.b: the false positives the original produces -------------------

def test_units_and_abbreviations_are_not_brands() -> None:
    text = "кабель 2 mm, потужність 20 W, роз'єм USB, клас IP65"
    assert v3.find_brand_mentions(text) == []
    # The original flags this document at the maximum score.
    assert v1.screen_missing_equivalent(_frame(text)).iloc[0] == 1.0


def test_english_boilerplate_is_not_a_brand() -> None:
    text = "Technical specification see annex page 2 of 3"
    assert v3.find_brand_mentions(text) == []
    assert v1.screen_missing_equivalent(_frame(text)).iloc[0] == 1.0


def test_generic_quoted_descriptor_is_not_a_brand() -> None:
    """The «журавель» case found in the audit sample: 'boom type', not a producer."""
    text = 'Стійки мікрофонні типу «журавель», колір чорний'
    assert all(m["pattern"] != "quoted_name" for m in v3.find_brand_mentions(text))
    assert v1.screen_missing_equivalent(_frame(text)).iloc[0] == 1.0


# --- Screen I.b: the true positives must survive -----------------------------

def test_type_introducer_excludes_quoted_descriptor() -> None:
    """«типу "X"» names a form factor, not a producer. Generalises the журавель case."""
    for text in (
        'Стійки мікрофонні типу "Журавель"',
        'Світильник типу «армстронг», білий',
        'труба типу: "гофра" 50мм',
    ):
        assert all(m["pattern"] != "quoted_name" for m in v3.find_brand_mentions(text)), text


def test_type_introducer_does_not_suppress_a_distant_quote() -> None:
    """The rule is a 20-character lookbehind, not a whole-document veto."""
    text = 'Обладнання типу промислове. Виробник "Кроненберг" постачає комплект.'
    assert any(m["pattern"] == "quoted_name" for m in v3.find_brand_mentions(text))


def test_real_latin_brand_is_detected() -> None:
    mentions = v3.find_brand_mentions("Принтер HP LaserJet Pro, чорний")
    assert any("LaserJet" in m["match"] for m in mentions)


def test_grounded_ukrainian_brand_term_is_detected() -> None:
    mentions = v3.find_brand_mentions("Торгова марка виробника не має значення")
    assert {m["pattern"] for m in mentions} & {"trademark_uk", "manufacturer_uk"}


# --- Screen I.b: the qualifier must be positional ----------------------------

def test_nearby_qualifier_clears_the_mention() -> None:
    text = "Принтер HP LaserJet Pro або еквівалент"
    assert v3.screen_missing_equivalent_v3(_frame(text)).iloc[0] == 0.0


def test_distant_qualifier_does_not_clear_the_mention() -> None:
    """The original subtracts qualifier counts document-wide, so an unrelated
    annex mention cancels a brand reference thousands of characters away."""
    text = "Принтер HP LaserJet Pro" + (" текст" * 400) + " або еквівалент"
    assert v3.screen_missing_equivalent_v3(_frame(text)).iloc[0] > 0.0
    assert v1.screen_missing_equivalent(_frame(text)).iloc[0] == 0.0


# --- Screen II.d: unknown must not be reported as zero -----------------------

def test_late_amendment_returns_nan_not_zero() -> None:
    out = v3.screen_late_amendments_v3(_frame("a", "b", "c"))
    assert out.isna().all()
    assert "98.1%" in v3.II_D_INFEASIBILITY_NOTE


# --- Relative scoring --------------------------------------------------------

def test_zscore_within_group_centres_each_group() -> None:
    values = pd.Series([1.0] * 30 + [5.0] * 30)
    groups = pd.Series(["a"] * 30 + ["b"] * 30)
    # Zero variance within each group -> NaN rather than a divide-by-zero artefact.
    assert v3.zscore_within(values, groups).isna().all()


def test_zscore_flags_the_outlier_within_its_own_group() -> None:
    import numpy as np
    rng = np.random.default_rng(0)
    vals = list(rng.normal(0.5, 0.05, 40)) + [0.95]
    values = pd.Series(vals)
    groups = pd.Series(["buyer_a"] * 41)
    z = v3.zscore_within(values, groups)
    assert z.iloc[-1] > 3.0


def test_small_groups_get_nan_not_an_unstable_estimate() -> None:
    values = pd.Series([0.1, 0.9, 0.5])
    groups = pd.Series(["tiny"] * 3)
    assert v3.zscore_within(values, groups).isna().all()


if __name__ == "__main__":
    failures = 0
    for name, fn in sorted(globals().items()):
        if name.startswith("test_") and callable(fn):
            try:
                fn()
                print(f"PASS {name}")
            except Exception as exc:  # noqa: BLE001 - standalone runner
                failures += 1
                print(f"FAIL {name}: {type(exc).__name__}: {exc}")
    print(f"\n{'ALL PASSED' if not failures else f'{failures} FAILED'}")
    raise SystemExit(1 if failures else 0)
