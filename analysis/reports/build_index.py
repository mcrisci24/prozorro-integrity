# © 2026 Mark Crisci. All rights reserved. Proprietary and confidential; see LICENSE.
"""Build deliverables/index.html: the one page that links to everything readable.

Mark's complaint was fair. Outputs had accumulated in three folders: visuals next to
forty CSVs in data/amcu, Word documents in docs/cartel, markdown write-ups somewhere
else again, and templates that look like pages. There was no single place to point a
supervisor at.

Everything a human opens now lands in deliverables/, and this builds the front door for
it. It lists only files that actually exist on disk, so a missing build shows as missing
rather than as a dead link.

    py -3.12 analysis/run.py build_index
"""
from __future__ import annotations

import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parents[1]))
from lib.paths import DELIV, DOCS  # noqa: E402

import datetime
import html as _html
import shutil

# (filename, title, one-line description) grouped by section
SECTIONS = [
    ("Start here", [
        ("Roman_One_Page_Summary.docx", "One-page summary for Roman",
         "One page in plain English: what we found, the seven recommendations, what we "
         "cannot say. Updated after the 5 November meeting."),
        ("Mark_Crisci_Results_Brief.docx", "Results brief",
         "Three pages. Everything that was found, the seven recommendations, and the "
         "caveats collected at the end."),
        ("methods_tree.html", "Methods tree",
         "The whole project as one interactive diagram: 56 steps across five tracks, "
         "colour-coded by whether each was a finding, a negative result or a withdrawn "
         "claim. Click any box to see what was done and why."),
    ]),
    ("The full write-up", [
        ("Mark_Crisci_Results_To_Date.docx", "Results to date",
         "Nineteen sections, every figure with its provenance and its caveat. Sections "
         "15 to 17 are the patterns, the seven recommendations, and the 5 November work "
         "on buyers, favouritism and subcontracting; 18 the 10 November meeting work; 19 how well "
         "every model performs and which became tools."),
        ("Methods_and_Model_Performance.docx", "Methods and model performance",
         "Every method explained: what kind it is (logistic regression, Poisson test, rules), what it predicts, how it was "
         "tested, and its precision, recall, F1, false positive rate, ROC and PR AUC and calibration. The 10 November "
         "meeting-note methods in most detail. Section 4.6: which models became tools, and the surprise-award test that failed."),
        ("Product_Strategy.docx", "From research to tools",
         "What oversight bodies could use and might pay for: the audit-finding coder, the Tender X-ray and the "
         "sanction-evasion monitor, with their evidence, who would use them, what is new, what it would take, and a pilot."),
        ("Prozorro_Findings_Oct2026.pptx", "Presentation, 27 October",
         "The deck as presented. Does not include the 29 October recommendations or the "
         "5 November findings."),
        ("Presentation_Script.docx", "Speaking script for the deck",
         "Slide by slide, in plain English."),
        ("Prozorro_Final_Presentation.pptx", "Final presentation",
         "Ten slides built around one question and two findings, revised after the professor's dry-run feedback; "
         "detail slides are hidden at the end for questions."),
        ("Prozorro_Final_Presentation_Script.docx", "Final presentation script",
         "Word for word, slide by slide, with each speaker marked; the same text is in the slide notes."),
        ("Prozorro_Final_Presentation_Script_Mark.docx", "Final presentation script, Mark's parts",
         "Mark's slides only, each with the line he takes over on."),
        ("Buyer_Steering_Joint_Nov2026.pptx", "Presentation, 17 November (with Peter)",
         "Seven slides, one point each: Peter's channel tests, where favoritism concentrates, what DASU's findings add, "
         "staged competition, and how well each model worked. Peter's slides are marked [Peter] in the notes."),
        ("Buyer_Steering_Appendix_Nov2026.pptx", "Appendix slides for questions, 17 November",
         "Fourteen slides cut from the talk, for questions: Peter's method, the case studies with corrected figures, the "
         "model map, the DASU coder and AMCU forecast with full diagnostics, text findings, the LLM test, clustering, and the rules."),
        ("Buyer_Steering_Script_Nov2026.docx", "Speaking script for the 17 November deck",
         "Word for word, slide by slide; the same text is in the slide notes."),
        ("Professor_Questions_Status_Mark_Crisci_v4.docx", "The professor's questions",
         "Each question from the first meeting, answered or scoped."),
        ("Cartel_Screening_Audit_Mark_Crisci.docx", "Cartel screening audit",
         "The audit of the existing paper, with a dated addendum."),
        ("AMCU_data_request_draft.md", "Draft request to AMCU",
         "English and Ukrainian, under the access to public information law. Not sent."),
    ]),
    ("Interactive", [
        ("cobidding_pairs.html", "Co-bidding pairs",
         "One row per pair of firms that bid on the same lots and share an owner. The "
         "win split as a bar, size tier and conviction count on each side."),
        ("ownership_network.html", "Ownership network",
         "The 367 firms in the 188 strict pairs, plus the other companies their owners "
         "hold, so successor firms are visible. The wider firm count is context around "
         "the links, not a count of suspect firms. Size tiers, AMCU decisions, public "
         "bodies and foreign owners, with a shortlist and CSV export."),
    ]),
    ("Technical write-ups", [
        ("C1_register_rebuild.md", "C1 Register rebuild", "Rebuilding the AMCU register."),
        ("C2_ownership_validation.md", "C2 Ownership validation",
         "The ownership enrichment result and the correction to it."),
        ("C3_enforcement_selection.md", "C3 Enforcement selection", "Who gets audited."),
        ("C4_results_table_audit.md", "C4 Results table audit",
         "The paper's own numbers, checked."),
        ("C5_professor_questions.md", "C5 Professor's questions",
         "Including the 24x result, the 188 pairs read by hand, and cover bidding."),
        ("C6_violation_relabelling.md", "C6 Violation relabelling",
         "Recovering the codes DASU stopped recording."),
        ("C7_what_is_corruption.md", "C7 What is corruption",
         "What the codes mean, base rates, clustering, foreign bidders, the join."),
        ("C8_warehouse_layers.md", "C8 Warehouse layers",
         "What is in the warehouse, and what GOLD already contained."),
        ("C9_data_provenance.md", "C9 Data provenance",
         "Who holds which data, why two counts of linked officers differed, and what "
         "the name-frequency cap does to every number in this work."),
        ("C10_nazk_register.md", "C10 The NAZK corruption register",
         "Ukraine's own corruption-offenders register: 44% of it is late declaration "
         "filings and under a third is criminal. The join to company ownership fails "
         "its own permutation null, and that failure is reported."),
        ("C11_criminal_route.md", "C11 The criminal route",
         "Ukraine's courts heard 2,495 procurement and bid-rigging cases across 2021 "
         "and 2022 and not one was criminal. What that means, and whether text "
         "mining the verdicts is worth it."),
        ("C12_pair_risk_model.md", "C12 The prediction model",
         "A forward-looking model: 2019-2022 behaviour predicting 2023-2026 AMCU "
         "decisions. 62% precision in the top 50 against a 17.6% base rate, but "
         "firm size alone gets most of the way, so it predicts enforcement "
         "exposure more than collusion."),
        ("C13_gold_empty_columns.md", "C13 Empty GOLD columns",
         "Twelve of GOLD's 83 signal columns are NULL in all 28.7M rows, including "
         "the AMCU flag and the document-metadata signal. Corrects three earlier "
         "claims."),
        ("C14_bid_timing.md", "C14 Bid timing",
         "Co-bidders filing minutes apart: a real pattern, 38 pairs at 10+ shared "
         "lots, that does not predict AMCU adjudication. Also corrects a headline "
         "number that was inflated by 3-lot pairs."),
        ("C15_criminal_convictions_join.md", "C15 Criminal convictions joined",
         "43,477 verdicts for fraud, embezzlement, abuse of office and bribery: 1,157 "
         "procurement convictions, mostly naming buyers; 4 of the 367 pair firms appear."),
        ("C16_buyers_favouritism_subcontracting.md", "C16 Buyers, favouritism, subcontracting",
         "The 5 November meeting: which buyers award to the 188 pairs, how spread out each "
         "buyer's business is, favouritism beyond what you would expect (lines up with "
         "DASU, not AMCU), cheapest or familiar, subcontracting, exclusion windows, and "
         "the martial-law masking trap."),
        ("C21_surprise_awards_and_tools.md", "C21 From models to tools",
         "The winner model fails as a surprise-award detector; the plain rule 'the cheapest bid lost' catches 99% of "
         "DASU unlawful-rejection findings (2.0x). The Tender X-ray and batch DASU coding built on what works."),
        ("C20_model_diagnostics.md", "C20 Model types and performance",
         "Every model and rule: what kind it is (logistic regression, Poisson test, rules) and its precision, recall, "
         "F1, false positive rate, ROC and PR AUC, calibration, on held-out data."),
        ("C19_sanctions_industries_triage_score.md", "C19 Sanctions, war industries, triage, company score",
         "Sanctioned firms win less and most leave, except in defence (2.6x). Linked bidders cluster in army "
         "clothing and food. A tie is the signal (8.6x), not the shape. A company flag tested forward (2.6x)."),
        ("C18_officers_court_names_refresh.md", "C18 Officers, named convictions, live refresh",
         "Favouritism per named procurement officer (161 pairs, DASU 54.5% vs 41.7%); "
         "suppliers follow a moving officer (17.7% vs 12.5%); 288 procurement convictions "
         "named via the NAZK register; the daily feed refresh."),
        ("C17_sole_traders_contacts.md", "C17 Sole traders, shared contacts, subcontract chains",
         "Sole traders are a quarter of all bids. Bidders on one lot with the same phone or "
         "email: both found guilty by AMCU 20.4% vs 1.1%. Sole traders tied to rival "
         "companies, the state register check, and who subcontracts to whom."),
        ("DATA.md", "Where every dataset lives",
         "All three sources, their sizes, who holds each, and the exact commands to "
         "obtain the ones too large for git."),
    ]),
]

PAGE = """<!doctype html>
<meta charset="utf-8">
<title>Prozorro corruption research</title>
<style>
  :root{{--ink:#1a1a1a;--grey:#5c5c5c;--line:#e0e0e0;--accent:#1f6f4a}}
  *{{box-sizing:border-box}}
  body{{margin:0;font:14px/1.5 -apple-system,Segoe UI,Roboto,Helvetica,Arial,sans-serif;
       color:var(--ink);background:#fff}}
  .wrap{{max-width:900px;margin:0 auto;padding:30px 24px 60px}}
  h1{{font-size:22px;margin:0 0 4px}}
  .sub{{color:var(--grey);margin:0 0 6px}}
  .when{{color:#999;font-size:12px;margin:0 0 26px}}
  h2{{font-size:15px;margin:30px 0 10px;padding-bottom:5px;
     border-bottom:2px solid var(--accent)}}
  a.card{{display:block;text-decoration:none;color:inherit;border:1px solid var(--line);
         border-radius:7px;padding:11px 14px;margin-bottom:8px}}
  a.card:hover{{border-color:var(--accent);background:#f7fbf9}}
  .t{{font-weight:600;color:var(--accent)}}
  .t .ext{{font-weight:400;color:#999;font-size:11.5px;margin-left:7px}}
  .d{{color:var(--grey);font-size:13px;margin-top:2px}}
  .missing{{opacity:.45;border-style:dashed}}
  .missing .t{{color:#999}}
  footer{{margin-top:36px;padding-top:14px;border-top:1px solid var(--line);
         color:var(--grey);font-size:12.5px}}
  code{{background:#f3f3f3;padding:1px 5px;border-radius:3px;font-size:12px}}
</style>
<div class="wrap">
<h1>Prozorro procurement corruption research</h1>
<p class="sub">Mark Crisci. Everything readable is in this folder; nothing here needs a
   script run to view it.</p>
<p class="when">Built {when}</p>
{body}
<footer>
  <p><b>© 2026 Mark Crisci. All rights reserved. Proprietary and confidential: no part of this work, including its methods, may be copied, distributed, presented or used without written permission.</b></p>
  <p>Analysis code is in <code>analysis/</code>. List it with
     <code>py -3.12 analysis/run.py</code> and run any step by name.
     Result CSVs stay next to their inputs under <code>data/</code>.</p>
  <p>A DASU finding is an auditor saying a buyer broke a procurement rule, not a
     conviction. An AMCU decision is an adjudicated finding of concerted action between
     firms. The two are not interchangeable.</p>
</footer>
</div>
"""


def main() -> None:
    DELIV.mkdir(parents=True, exist_ok=True)

    # copy the markdown write-ups in so the folder is self-contained
    copied = 0
    for sec, items in SECTIONS:
        for fn, _, _ in items:
            if fn.endswith(".md"):
                src = DOCS / fn
                if src.exists() and not (DELIV / fn).exists():
                    shutil.copy2(src, DELIV / fn)
                    copied += 1
                elif src.exists():
                    shutil.copy2(src, DELIV / fn)
    print(f"markdown write-ups synced into deliverables/")

    body, present, missing = [], 0, []
    for sec, items in SECTIONS:
        body.append(f"<h2>{_html.escape(sec)}</h2>")
        for fn, title, desc in items:
            ok = (DELIV / fn).exists()
            present += ok
            if not ok:
                missing.append(fn)
            cls = "card" if ok else "card missing"
            href = f'href="{fn}"' if ok else ""
            ext = fn.rsplit(".", 1)[-1].upper()
            note = "" if ok else " &middot; not built yet"
            body.append(
                f'<a class="{cls}" {href}><div class="t">{_html.escape(title)}'
                f'<span class="ext">{ext}{note}</span></div>'
                f'<div class="d">{_html.escape(desc)}</div></a>')

    out = DELIV / "index.html"
    out.write_text(PAGE.format(
        when=datetime.date.today().isoformat(), body="\n".join(body)), encoding="utf-8")
    print(f"wrote {out}")
    print(f"  {present} files linked, {len(missing)} missing")
    for m in missing:
        print(f"    missing: {m}")


if __name__ == "__main__":
    main()
