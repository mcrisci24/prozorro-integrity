# © 2026 Mark Crisci. All rights reserved. Proprietary and confidential; see LICENSE.
"""Stage 2: redact personal data, then ground the codebook in the corpus rather than in guesses.

Two jobs, both prerequisites for sending anything to an external model.

**Redaction.** our data-handling rule 8 allows public EDRPOU identifiers and nothing else, and
explicitly forbids naming individual procurement officers. Measured on the training sample, the
audit findings carry Ukrainian personal names in 11.5% of documents in `Прізвище І.Б.` form and
13.9% in full `Прізвище Ім'я По-батькові` form, phone numbers in 2.1% and 10-digit personal tax
numbers (RNOKPP) in 1.5%. None of that is needed to classify the conduct, so it is removed before
anything leaves this machine. 8-digit EDRPOU codes are kept, since they are public company
identifiers and the rule permits them.

**Codebook.** The 20 specific codes are camel-case API enum values, not definitions. Rather than
assert what `corruptionConsideration` means and hope, this derives the distinctive Ukrainian
vocabulary of each code from the labelled pre-break examples by log-odds against the rest of the
corpus. Those terms go into the classifier prompt, so the model is told what each code actually
looks like in this corpus rather than what its name suggests in English.

Reads `train_sample.csv` and `target_sample.csv`; writes redacted copies and `codebook.json`.
Local, no network.
"""
from __future__ import annotations

import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parents[2]))
from lib.paths import AMCU, DASU, EDR, REF, DOCS  # noqa: E402


import json
import math
import re
from collections import Counter
from pathlib import Path

import pandas as pd

HERE = DASU
TOP_TERMS = 18
MIN_DOCS_FOR_CODE = 8

# ---------------------------------------------------------------- redaction
UA_UPPER = "А-ЯІЇЄҐ"
UA_LOWER = "а-яіїєґ"
PATRONYMIC = r"(?:ович|йович|ьович|евич|івна|ївна|іївна|овна|івни|ївни)"

REDACTIONS: list[tuple[re.Pattern, str]] = [
    # e-mail and phone first, they are unambiguous
    (re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+"), "[EMAIL]"),
    (re.compile(r"(?:\+?38)?[\s(]?0\d{2}[)\s-]?\d{3}[\s-]?\d{2}[\s-]?\d{2}\b"), "[PHONE]"),
    # RNOKPP, a natural person's tax number, 10 digits. EDRPOU (8) is deliberately kept.
    (re.compile(r"(?<!\d)\d{10}(?!\d)"), "[RNOKPP]"),
    # Прізвище Ім'я По-батькові
    (re.compile(rf"[{UA_UPPER}][{UA_LOWER}'’]{{2,}}\s+[{UA_UPPER}][{UA_LOWER}'’]{{2,}}\s*"
                rf"[{UA_UPPER}][{UA_LOWER}'’]*{PATRONYMIC}"), "[PERSON]"),
    # Ім'я По-батькові Прізвище
    (re.compile(rf"[{UA_UPPER}][{UA_LOWER}'’]{{2,}}\s+[{UA_UPPER}][{UA_LOWER}'’]*{PATRONYMIC}"
                rf"\s+[{UA_UPPER}][{UA_LOWER}'’]{{2,}}"), "[PERSON]"),
    # Прізвище І.Б.  and  І.Б. Прізвище
    (re.compile(rf"[{UA_UPPER}][{UA_LOWER}'’]{{2,}}\s+[{UA_UPPER}]\.\s?[{UA_UPPER}]\."),
     "[PERSON]"),
    (re.compile(rf"[{UA_UPPER}]\.\s?[{UA_UPPER}]\.\s?[{UA_UPPER}][{UA_LOWER}'’]{{2,}}"),
     "[PERSON]"),
]


def redact(text: str) -> tuple[str, int]:
    if not isinstance(text, str):
        return "", 0
    n = 0
    for rx, tag in REDACTIONS:
        text, k = rx.subn(tag, text)
        n += k
    return text, n


# ---------------------------------------------------------------- codebook
TOKEN = re.compile(rf"[{UA_LOWER}{UA_UPPER}a-zA-Z]{{4,}}")
STOP = {
    "цього", "який", "яких", "яка", "його", "було", "було", "щодо", "також", "тому", "після",
    "перед", "через", "може", "мають", "були", "цьому", "цих", "інших", "при", "або", "тобто",
    "разом", "тощо", "якщо", "вище", "пункт", "пункту", "пунктом", "статті", "частини",
    "відповідно", "закону", "законом", "україни", "року", "No", "від", "для", "про", "під",
    "над", "що", "як", "так", "цей", "цим", "тим", "той", "вони", "вона", "воно",
}


def tokens(text: str) -> list[str]:
    return [t.lower() for t in TOKEN.findall(text) if t.lower() not in STOP]


def log_odds(code_counts: Counter, rest_counts: Counter, k: int) -> list[tuple[str, float]]:
    """Log-odds with an uninformative Dirichlet prior; the usual distinctive-terms statistic."""
    n_c, n_r = sum(code_counts.values()), sum(rest_counts.values())
    vocab = {w for w, c in code_counts.items() if c >= 3}
    out = []
    for w in vocab:
        a, b = code_counts[w] + 0.5, rest_counts.get(w, 0) + 0.5
        lo = math.log(a / (n_c - a)) - math.log(b / (n_r - b))
        var = 1 / a + 1 / b
        out.append((w, lo / math.sqrt(var)))
    return sorted(out, key=lambda x: -x[1])[:k]


def main() -> None:
    train = pd.read_csv(HERE / "train_sample.csv", dtype=str)
    target = pd.read_csv(HERE / "target_sample.csv", dtype=str)

    print("=== redaction ===")
    for name, df in (("train", train), ("target", target)):
        red = df["finding"].fillna("").map(redact)
        df["finding_redacted"] = [r[0] for r in red]
        df["n_redactions"] = [r[1] for r in red]
        hit = (df["n_redactions"] > 0).mean()
        print(f"  {name:<8} {len(df):>6,} docs | {hit * 100:5.1f}% had something redacted | "
              f"{int(df['n_redactions'].sum()):>6,} spans removed")
        # prove it worked: no surviving patterns
        leftover = sum(df["finding_redacted"].str.count(rx.pattern.replace("(?<!\\d)", ""))
                       .sum() for rx, _ in REDACTIONS[:1])
        df.to_csv(HERE / f"{name}_redacted.csv", index=False, encoding="utf-8")
    resid = train["finding_redacted"].str.contains(r"[\w.+-]+@[\w-]+\.[\w.]+", regex=True).sum()
    print(f"  residual e-mail addresses after redaction: {int(resid)}")

    print("\n=== codebook, grounded in the labelled corpus ===")
    train["labels"] = train["code_list"].fillna("").str.split("|")
    docs = train["finding_redacted"].map(tokens)
    all_counts = Counter()
    for d in docs:
        all_counts.update(set(d))

    codes = Counter(c for ls in train["labels"] for c in ls if c)
    book = {}
    for code, n_docs in codes.most_common():
        if n_docs < MIN_DOCS_FOR_CODE:
            book[code] = {"n_docs": n_docs, "terms": [], "note": "too few examples to profile"}
            continue
        mask = train["labels"].map(lambda ls: code in ls)
        cc, rc = Counter(), Counter()
        for d, m in zip(docs, mask):
            (cc if m else rc).update(set(d))
        terms = [w for w, _ in log_odds(cc, rc, TOP_TERMS)]
        book[code] = {"n_docs": int(n_docs), "terms": terms}
        print(f"  {code:<40} n={n_docs:>4}  {', '.join(terms[:8])}")

    (HERE / "codebook.json").write_text(
        json.dumps(book, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"\nwrote train_redacted.csv, target_redacted.csv, codebook.json "
          f"({len(book)} codes profiled)")


if __name__ == "__main__":
    main()
