# © 2026 Mark Crisci. All rights reserved. Proprietary and confidential; see LICENSE.
"""Stage 3: label the uncoded conclusions with an LLM, and measure whether the labels are any good.

The point of this stage is not that an LLM can produce labels. It obviously can. The point is
that the October 2024 break gives us a free and unusually clean way to *check* them: for every
conclusion before the break we know the codes DASU itself assigned, so we can run the same
classifier on that period and compare. A labelling method that cannot reproduce the official
codes on the period where they exist should not be trusted on the period where they do not.

So this runs in two modes:

  validate   on pre-break conclusions whose official codes are known. Reports per-code
             precision, recall and F1, plus micro and macro averages and exact-set match.
  apply      on post-break conclusions that have no code, producing the labels.

The prompt carries the 20 official codes together with the distinctive Ukrainian terms derived
from the labelled corpus in stage 2, so the model is told what each code looks like in this
corpus rather than inferring it from an English camel-case name.

Input text is redacted (stage 2). Nothing with a personal name, phone, e-mail or personal tax
number is sent anywhere.

Responses are cached on disk by content hash, so re-running costs nothing and the experiment is
reproducible. Token usage and cost are logged.
"""
from __future__ import annotations

import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parents[2]))
from lib.paths import AMCU, DASU, DOCS, EDR, REF, require  # noqa: E402


import argparse
import hashlib
import json
import os
import re
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pandas as pd

HERE = DASU
CACHE = HERE / "llm_cache"
MAX_CHARS = 14000           # covers p95 of the training findings
DEFAULT_MODEL = "gemini-2.5-flash"
DEFAULT_PROVIDER = "gemini"
# published per-million-token prices, for the cost line only
PRICES = {"gpt-4.1-mini": (0.40, 1.60), "gpt-4.1": (2.00, 8.00), "gpt-4.1-nano": (0.10, 0.40),
          "gemini-2.5-flash": (0.30, 2.50), "gemini-2.0-flash": (0.10, 0.40),
          "gemini-2.5-flash-lite": (0.10, 0.40)}

SYSTEM = """You classify conclusions written by Ukraine's State Audit Service (DASU) after it
monitors a public procurement on the Prozorro platform.

Your job is to assign the official violation codes that DASU itself would have assigned. Until
October 2024 DASU attached these codes to every conclusion. It then stopped, while continuing to
describe the same conduct in prose. You are recovering the codes.

Rules:
- Assign every code that the text supports. Conclusions are routinely multi-label.
- Assign a code only if the text states that conduct as a finding, not if it is merely mentioned
  as background, as the auditee's argument, or as something checked and found compliant.
- If a violation is described but none of the specific codes fit, return ["other"].
- If the text states that no violation was found, return [].
- Output JSON only, no prose."""

USER_TEMPLATE = """Official violation codes, with the Ukrainian terms most distinctive of each
in the labelled corpus:

{codebook}

Conclusion text (Ukrainian, personal data redacted):
---
{text}
---

Return JSON exactly of the form:
{{"codes": ["codeName", ...], "primary": "codeName", "confidence": 0.0-1.0, "rationale_en": "one short sentence in English"}}
"""

GLOSS = {
    "corruptionAwarded": "violations when determining the winner or rejecting/qualifying bidders",
    "corruptionBiddingDocuments": "the tender documentation itself breaches the law",
    "corruptionPublicDisclosure": "failure to publish, or late/incorrect publication, on Prozorro",
    "corruptionCancelled": "unlawful cancellation or annulment of the procedure",
    "documentsForm": "the form or content of documents does not meet the prescribed template",
    "corruptionProcurementMethodType": "the wrong procurement method was used, typically an unjustified negotiated procedure",
    "corruptionFailureDocuments": "failure to provide documents or information when required",
    "corruptionContracting": "violations when concluding the contract, including a void contract",
    "corruptionChanges": "unlawful amendment of an existing contract, e.g. price or volume",
    "corruptionDescription": "unlawful description of the subject of procurement, including wrong CPV",
    "rejectionOfBidsNotByLaw": "a bid was rejected on grounds the law does not allow",
    "corruptionConsideration": "violations in considering and evaluating bids",
    "corruptionUntimely": "untimely action, e.g. late reply to a clarification request",
    "useProceduresNotByLaw": "use of a procedure that the law does not permit in the circumstances",
    "corruptionBidSecurity": "violations concerning bid security (tender guarantee)",
    "notComplyDecisionACU": "failure to comply with a decision of the Antimonopoly Committee",
    "contractsWithoutProcurement": "a contract concluded without running any procurement procedure",
    "servicesWithoutProcurementProcedure": "services obtained without a procurement procedure",
    "deadlineForThePublicationDocumentation": "the documentation publication deadline was missed",
    "inaccuratePersonalData": "inaccurate personal data",
}


def build_codebook_block() -> str:
    book = json.loads((HERE / "codebook.json").read_text(encoding="utf-8"))
    lines = []
    for code, gloss in GLOSS.items():
        terms = book.get(code, {}).get("terms", [])
        t = f"  distinctive terms: {', '.join(terms[:12])}" if terms else \
            "  (too rare in the corpus to profile)"
        lines.append(f"- {code}: {gloss}\n{t}")
    lines.append("- other: a violation that none of the above describes")
    return "\n".join(lines)


def cache_key(model: str, text: str) -> Path:
    h = hashlib.sha256((model + "\x00" + SYSTEM + "\x00" + text).encode("utf-8")).hexdigest()
    return CACHE / f"{h}.json"


def make_client(provider: str):
    """Either backend. Gemini is preferred: it has a free tier that covers this job."""
    if provider == "gemini":
        from google import genai
        key = os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")
        if not key:
            sys.exit("Set GEMINI_API_KEY. Free key: https://aistudio.google.com/apikey")
        return ("gemini", genai.Client(api_key=key))
    import openai
    if not os.environ.get("OPENAI_API_KEY"):
        sys.exit("OPENAI_API_KEY is not set")
    return ("openai", openai.OpenAI())


def _call(kind, client, model: str, body: str) -> tuple[dict, int, int]:
    if kind == "gemini":
        from google.genai import types
        r = client.models.generate_content(
            model=model,
            contents=body,
            config=types.GenerateContentConfig(
                system_instruction=SYSTEM, temperature=0,
                response_mime_type="application/json"))
        u = r.usage_metadata
        return (json.loads(r.text),
                getattr(u, "prompt_token_count", 0) or 0,
                getattr(u, "candidates_token_count", 0) or 0)
    r = client.chat.completions.create(
        model=model, temperature=0,
        response_format={"type": "json_object"},
        messages=[{"role": "system", "content": SYSTEM},
                  {"role": "user", "content": body}])
    return (json.loads(r.choices[0].message.content),
            r.usage.prompt_tokens, r.usage.completion_tokens)


def classify_one(client, model: str, codebook: str, text: str, retries: int = 4) -> dict:
    body = USER_TEMPLATE.format(codebook=codebook, text=text[:MAX_CHARS])
    ck = cache_key(model, body)
    if ck.exists():
        d = json.loads(ck.read_text(encoding="utf-8"))
        d["_cached"] = True
        return d
    for attempt in range(retries):
        try:
            kind, cl = client
            out, tin, tout = _call(kind, cl, model, body)
            out["_in_tokens"], out["_out_tokens"] = tin, tout
            CACHE.mkdir(exist_ok=True)
            ck.write_text(json.dumps(out, ensure_ascii=False), encoding="utf-8")
            out["_cached"] = False
            return out
        except Exception as e:                                    # noqa: BLE001
            if attempt == retries - 1:
                return {"codes": [], "primary": None, "confidence": 0.0,
                        "rationale_en": "", "_error": f"{type(e).__name__}: {e}"[:200]}
            time.sleep(2 ** attempt * 2)
    return {}


def run_batch(df: pd.DataFrame, model: str, workers: int,
              provider: str = "gemini") -> pd.DataFrame:
    client = make_client(provider)
    codebook = build_codebook_block()
    texts = df["finding_redacted"].fillna("").tolist()
    t0 = time.perf_counter()
    done = [0]

    def work(t):
        r = classify_one(client, model, codebook, t)
        done[0] += 1
        if done[0] % 50 == 0:
            print(f"    {done[0]}/{len(texts)}  {time.perf_counter() - t0:.0f}s", flush=True)
        return r

    with ThreadPoolExecutor(max_workers=workers) as ex:
        res = list(ex.map(work, texts))

    out = df.copy()
    out["pred_codes"] = ["|".join(r.get("codes") or []) for r in res]
    out["pred_primary"] = [r.get("primary") for r in res]
    out["pred_confidence"] = [r.get("confidence") for r in res]
    out["rationale_en"] = [r.get("rationale_en") for r in res]
    out["llm_error"] = [r.get("_error") for r in res]

    cached = sum(1 for r in res if r.get("_cached"))
    tin = sum(r.get("_in_tokens", 0) for r in res)
    tout = sum(r.get("_out_tokens", 0) for r in res)
    pin, pout = PRICES.get(model, (0, 0))
    print(f"  {len(res):,} documents | {cached:,} from cache | "
          f"{time.perf_counter() - t0:.0f}s")
    print(f"  tokens in {tin:,} out {tout:,} | estimated cost "
          f"${tin / 1e6 * pin + tout / 1e6 * pout:.2f} (new calls only)")
    errs = [r for r in res if r.get("_error")]
    if errs:
        print(f"  WARNING: {len(errs)} of {len(res)} calls failed after retries")
        print(f"  first error: {errs[0]['_error']}")
        if len(errs) > 0.2 * len(res):
            raise SystemExit("ABORT: more than 20% of calls failed; "
                             "metrics computed on this would be meaningless")
    return out


def evaluate(df: pd.DataFrame) -> None:
    gold = df["code_list"].fillna("").map(lambda s: {c for c in s.split("|") if c})
    pred = df["pred_codes"].fillna("").map(lambda s: {c for c in s.split("|") if c and c != "other"})

    codes = sorted({c for s in gold for c in s} | {c for s in pred for c in s})
    print(f"\n{'code':<42}{'n gold':>8}{'n pred':>8}{'prec':>8}{'rec':>8}{'F1':>8}")
    rows, tp_t, fp_t, fn_t, f1s = [], 0, 0, 0, []
    for c in codes:
        g = gold.map(lambda s: c in s)
        p = pred.map(lambda s: c in s)
        tp = int((g & p).sum()); fp = int((~g & p).sum()); fn = int((g & ~p).sum())
        prec = tp / (tp + fp) if tp + fp else float("nan")
        rec = tp / (tp + fn) if tp + fn else float("nan")
        f1 = 2 * prec * rec / (prec + rec) if prec and rec and (prec + rec) else 0.0
        tp_t += tp; fp_t += fp; fn_t += fn
        if int(g.sum()) >= 5:
            f1s.append(f1)
        print(f"{c:<42}{int(g.sum()):>8}{int(p.sum()):>8}{prec:>8.3f}{rec:>8.3f}{f1:>8.3f}")
        rows.append({"code": c, "n_gold": int(g.sum()), "n_pred": int(p.sum()),
                     "precision": prec, "recall": rec, "f1": f1})
    mp = tp_t / (tp_t + fp_t) if tp_t + fp_t else 0
    mr = tp_t / (tp_t + fn_t) if tp_t + fn_t else 0
    print(f"\n  micro precision {mp:.3f}  recall {mr:.3f}  "
          f"F1 {2 * mp * mr / (mp + mr) if mp + mr else 0:.3f}")
    print(f"  macro F1 over codes with 5+ gold examples ({len(f1s)} codes): "
          f"{sum(f1s) / len(f1s) if f1s else 0:.3f}")
    exact = (gold == pred).mean()
    anyov = [len(g & p) > 0 for g, p in zip(gold, pred)]
    print(f"  exact label-set match      {exact:.3f}")
    print(f"  at least one correct code  {sum(anyov) / len(anyov):.3f}")
    pd.DataFrame(rows).to_csv(HERE / "validation_per_code.csv", index=False)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=["validate", "apply"])
    ap.add_argument("--n", type=int, default=400)
    ap.add_argument("--model", default=DEFAULT_MODEL)
    ap.add_argument("--provider", default=DEFAULT_PROVIDER, choices=["gemini", "openai"])
    ap.add_argument("--workers", type=int, default=8)
    a = ap.parse_args()

    if a.mode == "validate":
        df = pd.read_csv(require(HERE / "train_redacted.csv"), dtype=str)
        df = df[df["finding_redacted"].str.len() > 200]
        # stratify by primary (first) gold code so rare codes survive the sample
        df["_strat"] = df["code_list"].fillna("").str.split("|").str[0]
        df = (df.groupby("_strat", group_keys=False)
                .apply(lambda g: g.sample(min(len(g), max(3, a.n // df["_strat"].nunique())),
                                          random_state=0))
                .reset_index(drop=True))
        print(f"=== validate on {len(df):,} pre-break conclusions with known codes ===")
        out = run_batch(df, a.model, a.workers, a.provider)
        out.to_csv(HERE / "validation_predictions.csv", index=False, encoding="utf-8")
        evaluate(out)
    else:
        df = pd.read_csv(require(HERE / "target_redacted.csv"), dtype=str)
        df = df[df["finding_redacted"].str.len() > 200].head(a.n)
        print(f"=== apply to {len(df):,} post-break conclusions with no official code ===")
        out = run_batch(df, a.model, a.workers, a.provider)
        out.to_csv(HERE / "target_predictions.csv", index=False, encoding="utf-8")
        pc = out["pred_codes"].fillna("").str.split("|").explode()
        pc = pc[pc != ""].value_counts()
        print(f"\n{'recovered code':<42}{'n':>8}{'share of docs':>15}")
        for c, n in pc.items():
            print(f"{c:<42}{n:>8,}{n / len(out) * 100:>14.1f}%")
        none = (out["pred_codes"].fillna("") == "").mean()
        print(f"\n  documents the model declined to code: {none * 100:.1f}%")


if __name__ == "__main__":
    main()
