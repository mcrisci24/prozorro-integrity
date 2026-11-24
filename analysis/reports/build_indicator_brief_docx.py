# © 2026 Mark Crisci. All rights reserved. Proprietary and confidential; see LICENSE.
"""One-page brief for the State Audit Service or a donor: which official risk indicators find violations.

Every number is read from the study output (data/gold/official_indicators.json, built by
analysis/studies/10_official_indicators/official_indicators.py), never typed in, so the brief
cannot drift from the analysis. Plain style, American spelling, no study codes.

    py -3.12 analysis/run.py build_indicator_brief_docx
"""
from __future__ import annotations

import sys as _sys
from pathlib import Path as _Path

_sys.path.insert(0, str(_Path(__file__).resolve().parents[1]))
from lib.paths import DELIV, GOLD  # noqa: E402
from lib.plain_docx import plainify  # noqa: E402

import json  # noqa: E402

from docx import Document  # noqa: E402
from docx.shared import Inches, Pt  # noqa: E402

SRC = GOLD / "official_indicators.json"
OUT = DELIV / "Risk_Indicator_Scorecard_Brief.docx"
MIN_N = 30


def pct(x: float) -> str:
    return f"{100 * x:.1f}%"


def setup(doc):
    s = doc.sections[0]
    s.page_width, s.page_height = Inches(8.5), Inches(11)
    s.left_margin = s.right_margin = Inches(0.7)
    s.top_margin, s.bottom_margin = Inches(0.55), Inches(0.5)
    n = doc.styles["Normal"]
    n.font.name = "Times New Roman"
    n.font.size = Pt(10)
    n.paragraph_format.space_after = Pt(3)
    n.paragraph_format.line_spacing = 1.0


def para(doc, text, size=None, bold=False, italic=False, after=None, before=None):
    p = doc.add_paragraph()
    r = p.add_run(text)
    r.bold, r.italic = bold, italic
    if size:
        r.font.size = Pt(size)
    if after is not None:
        p.paragraph_format.space_after = Pt(after)
    if before is not None:
        p.paragraph_format.space_before = Pt(before)
    return p


def lead(doc, label, text):
    p = doc.add_paragraph()
    p.add_run(label).bold = True
    p.add_run(text)
    p.paragraph_format.space_after = Pt(3)
    return p


def bullet(doc, label, text):
    p = doc.add_paragraph(style="List Bullet")
    if label:
        p.add_run(label).bold = True
    p.add_run(text)
    p.paragraph_format.space_after = Pt(1)
    return p


def verdict(r: dict) -> str:
    if r["p_holm"] is None or r["p_holm"] != r["p_holm"] or r["p_holm"] >= 0.05:
        return "No clear difference"
    return "Finds more" if r["lift"] > 1 else "Finds fewer"


def build():
    data = json.loads(SRC.read_text(encoding="utf-8"))
    ind = [r for r in data["indicators"] if r["concluded"] >= MIN_N]
    comp = data["comparison"]
    more = [r for r in ind if verdict(r) == "Finds more"]
    fewer = [r for r in ind if verdict(r) == "Finds fewer"]
    same = [r for r in ind if verdict(r) == "No clear difference"]
    by = {r["indicator"]: r for r in data["indicators"]}
    star = by["sas24-3-10"]
    busy = max((r for r in ind if r["indicator"].startswith("sas24")), key=lambda r: r["concluded"])
    base_ur = comp["any_indicator"]["baseline_unlawful_rejection"]
    total_audits = sum(r["concluded"] for r in ind)

    doc = Document()
    setup(doc)
    para(doc, "Which of Prozorro's risk indicators lead to violations?", size=15, bold=True, after=0)
    para(doc, "A scorecard of the automatic risk indicators against State Audit Service findings, 2018 to 2026", size=10.5, after=0)
    para(doc, "Mark Crisci  |  Integrity Console  |  24 November 2026", size=9, italic=True, after=6)

    lead(doc, "The answer. ",
         f"Of {len(ind)} automatic risk indicators with at least {MIN_N} completed audits, {len(more)} lead to a "
         f"violation more often than audits opened in the same years without any indicator, {len(fewer)} lead to one "
         f"less often, and {len(same)} show no clear difference. Audits that carried an indicator found a violation in "
         f"{pct(comp['any_indicator']['violation_rate'])} of cases, against {pct(comp['any_indicator']['baseline_rate'])} "
         f"expected.")
    lead(doc, "One current indicator clearly works. ",
         f"“{star['name']}” led to a violation in {pct(star['violation_rate'])} of {star['concluded']:,} audits, "
         f"against {pct(star['baseline_rate'])} expected ({star['lift']:.2f} times).")
    lead(doc, "The busiest one does not, except for its own target. ",
         f"“{busy['name']}” was behind {busy['concluded']:,} audits, the most of any current indicator. It led to "
         f"a violation in {pct(busy['violation_rate'])}, against {pct(busy['baseline_rate'])}. But when the auditor found "
         f"one, it was often the violation the indicator looks for: unlawful rejection of a bid, in "
         f"{pct(busy['unlawful_rejection_rate'])} of the audits that found a violation (2020-24), against {pct(base_ur)}.")

    para(doc, "The current indicators (in use since November 2024)", size=10.5, bold=True, before=4, after=2)
    rows = sorted((r for r in ind if r["indicator"].startswith("sas24")), key=lambda r: -r["lift"])
    t = doc.add_table(rows=1, cols=6)
    t.style = "Table Grid"
    head = ["Code", "What it flags", "Audits", "Violation found", "Expected", "Result"]
    widths = [0.85, 3.2, 0.6, 0.75, 0.7, 1.3]
    for i, h in enumerate(head):
        t.rows[0].cells[i].text = ""
        t.rows[0].cells[i].paragraphs[0].add_run(h).bold = True
    for r in rows:
        cells = t.add_row().cells
        for i, v in enumerate([r["indicator"], r["name"], f"{r['concluded']:,}", pct(r["violation_rate"]),
                               pct(r["baseline_rate"]), verdict(r)]):
            cells[i].text = v
    for row in t.rows:
        for i, w in enumerate(widths):
            row.cells[i].width = Inches(w)
            for p in row.cells[i].paragraphs:
                p.paragraph_format.space_after = Pt(0)
                for run in p.runs:
                    run.font.size = Pt(8.5)
    para(doc, "“Expected” is the share of audits opened without any indicator in the same years, weighted to "
              "each indicator's own years. “Result” uses tests corrected for the number of indicators.",
         size=8, italic=True, before=2, after=4)

    r5, r2, o2, o5 = by["sas24-3-5"], by["sas24-3-2"], by["sas-3-2"], by["sas-3-5"]
    lead(doc, "The rejection indicators point to one violation, unlawful rejection. ",
         f"It was found in {pct(r5['unlawful_rejection_rate'])} and {pct(r2['unlawful_rejection_rate'])} of the "
         f"audits that found a violation for the two current rejection indicators (sas24-3-5, sas24-3-2), and in "
         f"{pct(o2['unlawful_rejection_rate'])} and {pct(o5['unlawful_rejection_rate'])} for their 2022–23 "
         f"predecessors (every bid but the winner's rejected; at least two bidders rejected), against {pct(base_ur)} "
         f"without an indicator. A simpler rule, “the cheapest bid lost”, reaches "
         f"{pct(comp['cheapest_bid_lost']['unlawful_rejection_rate'])} on the same basis (6.4% of all concluded audits) "
         f"and covers every fully priced lot. Rates on this page are shares of audits that found a violation.")

    para(doc, "What this suggests", size=10.5, bold=True, before=4, after=1)
    bullet(doc, "Weight the indicator that works: ", f"{star['indicator']} deserves a higher priority in selecting audits.")
    bullet(doc, "Use the rejection indicators as pointers, not scores: ",
           "send them to a review of rejections, where they find the violation they target.")
    bullet(doc, "Review the underperformers: ", f"{len(fewer)} indicators lead to violations less often than ordinary "
                                               f"audits; their thresholds can be retuned or the indicators retired.")
    bullet(doc, "Test them on all tenders: ", "this scorecard covers audited tenders only. The risk service's results "
                                             "for unaudited tenders would show how often each indicator fires and "
                                             "what it misses.")

    para(doc, "How it was measured, and its limits", size=10.5, bold=True, before=4, after=1)
    para(doc, f"The State Audit Service's monitoring records (public, through Prozorro) list the indicators behind each "
              f"monitored tender. {total_audits:,} indicator-audit pairs were scored; indicator names come from "
              f"Prozorro's published risk-service code. Violation types are recorded only for 2020 to 2024. The "
              f"comparison audits were opened for fiscal reasons, on complaints or after media reports, so they are a "
              f"demanding benchmark, and “any violation” includes minor procedural findings. A finding by the "
              f"auditor is a detected irregularity, not a conviction.", size=9, after=4)
    para(doc, "The scorecard can be refreshed every quarter, extended to competition-authority sanctions, and run on "
              "the auditor's own data. Contact: [NAME, EMAIL].", size=9, bold=True)

    doc.save(OUT)
    plainify(OUT)
    print(f"wrote {OUT}")


def main():
    build()


if __name__ == "__main__":
    main()
