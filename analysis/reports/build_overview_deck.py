# © 2026 Mark Crisci. All rights reserved. Proprietary and confidential; see LICENSE.
"""Integrity Console overview deck (24 November 2026): the high-level redesign the professor asked for.

One message per slide, few numbers, product screenshots; every detailed result moves to the appendix.
Same visual language as the October deck (Cambria titles, Calibri text, teal on light cards, dark title
and closing slides). Figures: docs/audit/P11 (part 2), docs/forecast/F1-F3, data/gold/validation_audit.json,
data/gold/forecast/model_report.json; screenshots from platform/apps/web/e2e/deck-screens.mjs.

    py -3.12 analysis/reports/build_overview_deck.py
"""
from __future__ import annotations

import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parents[1]))
from lib.paths import DELIV  # noqa: E402

import json  # noqa: E402

from pptx import Presentation  # noqa: E402
from pptx.dml.color import RGBColor  # noqa: E402
from pptx.enum.shapes import MSO_SHAPE  # noqa: E402
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN  # noqa: E402
from pptx.util import Inches, Pt  # noqa: E402

OUT = DELIV / "Integrity_Console_Overview_Nov2026.pptx"
FIG = DELIV / "figures" / "deck"
GOLD = DELIV.parent / "data" / "gold"
DARK, INK, BODY, MUTED = "1C2126", "1C2126", "36454F", "6B7A85"
TEAL, SEA, CARD, WHITE, TERRA, GOLDC = "028090", "00A896", "F1F4F5", "FFFFFF", "B85042", "C98A1B"
HEAD, TEXT = "Cambria", "Calibri"
W, H = 13.333, 7.5


def rgb(h):
    return RGBColor.from_string(h)


def box(s, x, y, w, h, fill=None, shape=MSO_SHAPE.RECTANGLE, line=None, name=None):
    b = s.shapes.add_shape(shape, Inches(x), Inches(y), Inches(w), Inches(h))
    if fill:
        b.fill.solid(); b.fill.fore_color.rgb = rgb(fill)
    else:
        b.fill.background()
    if line:
        b.line.color.rgb = rgb(line); b.line.width = Pt(1.25)
    else:
        b.line.fill.background()
    b.shadow.inherit = False
    if shape == MSO_SHAPE.ROUNDED_RECTANGLE:
        b.adjustments[0] = 0.08
    if name:
        b.name = name
    return b


def text(s, x, y, w, h, paras, size=16, color=BODY, font=TEXT, bold=False, italic=False, align=PP_ALIGN.LEFT,
         anchor=MSO_ANCHOR.TOP, space=6, name=None):
    tb = s.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    if name:
        tb.name = name
    tf = tb.text_frame
    tf.word_wrap = True
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    tf.vertical_anchor = anchor
    for i, p in enumerate([paras] if isinstance(paras, str) else paras):
        para = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        para.alignment = align
        para.space_after = Pt(space)
        for t, o in ([(p, {})] if isinstance(p, str) else p):
            r = para.add_run()
            r.text = t
            f = r.font
            f.name, f.size = o.get("font", font), Pt(o.get("size", size))
            f.bold, f.italic = o.get("bold", bold), o.get("italic", italic)
            f.color.rgb = rgb(o.get("color", color))
    return tb


def title(s, t, sub=None, dark=False):
    text(s, 0.7, 0.45, 11.9, 0.9, t, size=34, color=WHITE if dark else INK, font=HEAD, bold=True,
         anchor=MSO_ANCHOR.MIDDLE, name="Title")
    if sub:
        text(s, 0.7, 1.32, 11.9, 0.5, sub, size=17, color="C9D3D8" if dark else MUTED, name="Subtitle")


def notes(s, t):
    s.notes_slide.notes_text_frame.text = t


def bg(s, color):
    s.background.fill.solid()
    s.background.fill.fore_color.rgb = rgb(color)


def num_circle(s, x, y, n, color=TEAL, d=0.55):
    c = box(s, x, y, d, d, color, MSO_SHAPE.OVAL)
    text(s, x, y + 0.08, d, d - 0.1, str(n), size=18, color=WHITE, font=HEAD, bold=True, align=PP_ALIGN.CENTER)
    return c


def card(s, x, y, w, h, head, body, big=None, big_color=TEAL, fill=CARD, head_size=19, body_size=15):
    box(s, x, y, w, h, fill, MSO_SHAPE.ROUNDED_RECTANGLE)
    yy = y + 0.28
    if big:
        text(s, x + 0.3, yy, w - 0.6, 0.85, big, size=40, color=big_color, font=HEAD, bold=True)
        yy += 0.95
    text(s, x + 0.3, yy, w - 0.6, 0.6, head, size=head_size, color=INK, bold=True)
    text(s, x + 0.3, yy + 0.55, w - 0.6, h - (yy - y) - 0.7, body, size=body_size, color=BODY)


def picture(s, path, x, y, w=None, h=None):
    kw = {}
    if w:
        kw["width"] = Inches(w)
    if h:
        kw["height"] = Inches(h)
    pic = s.shapes.add_picture(str(path), Inches(x), Inches(y), **kw)
    pic.line.color.rgb = rgb("D5DCE0"); pic.line.width = Pt(0.75)
    return pic


def table(s, x, y, w, cols, rows, widths, size=12, row_h=0.36, head_fill=TEAL):
    shp = s.shapes.add_table(len(rows) + 1, len(cols), Inches(x), Inches(y), Inches(w), Inches(row_h * (len(rows) + 1)))
    tb = shp.table
    for j, wd in enumerate(widths):
        tb.columns[j].width = Inches(wd)
    for i, row in enumerate([cols] + rows):
        for j, v in enumerate(row):
            cell = tb.cell(i, j)
            cell.fill.solid()
            cell.fill.fore_color.rgb = rgb(head_fill if i == 0 else (WHITE if i % 2 else CARD))
            cell.margin_left = cell.margin_right = Inches(0.08)
            cell.margin_top = cell.margin_bottom = Inches(0.03)
            tf = cell.text_frame
            tf.word_wrap = True
            tf.paragraphs[0].text = ""
            r = tf.paragraphs[0].add_run()
            r.text = str(v)
            r.font.size, r.font.name = Pt(size), TEXT
            r.font.bold = i == 0
            r.font.color.rgb = rgb(WHITE if i == 0 else BODY)
    return tb


def build() -> None:
    va = json.loads((GOLD / "validation_audit.json").read_text(encoding="utf-8"))
    fr = json.loads((GOLD / "forecast" / "model_report.json").read_text(encoding="utf-8"))
    chosen = fr["gate_result"]["model"]
    fin = fr["folds"]["final"]["models"][chosen]["by_h"]["12"]
    fresh = fr["folds"]["fresh"]["models"][chosen]["by_h"]["6"]
    s1 = va["S1"]["of_concluded"]
    s3 = va["S3"]["contact_tie"]

    prs = Presentation()
    prs.slide_width, prs.slide_height = Inches(W), Inches(H)
    blank = prs.slide_layouts[6]
    add = lambda: prs.slides.add_slide(blank)

    # 1 -------------------------------------------------------------------------------- title
    s = add(); bg(s, DARK)
    text(s, 0.9, 1.0, 9, 0.4, "INTEGRITY CONSOLE", size=15, color=SEA, bold=True)
    text(s, 0.9, 1.6, 11.2, 2.2, "Seeing integrity risk in Ukraine's public procurement before the money is gone",
         size=44, color=WHITE, font=HEAD, bold=True)
    text(s, 0.9, 4.25, 10.5, 1.0, "Open procurement records, joined and tested against what auditors and regulators "
         "later found", size=20, color="C9D3D8")
    text(s, 0.9, 6.45, 10, 0.4, "Mark Crisci  ·  November 2026", size=14, color="8FA0A9")
    notes(s, "Integrity Console turns Ukraine's open procurement records into evidence an auditor can act on. "
             "Today: the problem, what we built, how we know which parts work, the new forward-looking forecast, "
             "and who would use it. The detailed statistics are in the appendix.")

    # 2 -------------------------------------------------------------------------------- problem
    s = add(); bg(s, WHITE)
    title(s, "The records are open; the capacity to read them is not")
    text(s, 0.7, 1.75, 5.6, 3.0, [[("1 in 40", {"size": 88, "color": TEAL, "font": HEAD, "bold": True})]], size=88)
    text(s, 0.7, 3.45, 5.4, 1.4, "tenders that drew bids in 2023-25 was ever audited by the state auditor",
         size=22, color=INK)
    for i, (h_, b_) in enumerate([
        ("Millions of bids, few auditors", "Every tender is published, but no one can read them all."),
        ("Evidence sits in separate registers", "Bids, companies, audit findings and competition cases are not linked."),
        ("Wartime raises the stakes", "Reconstruction money will flow through the same system."),
    ]):
        yy = 1.85 + i * 1.55
        num_circle(s, 7.0, yy, i + 1)
        text(s, 7.8, yy - 0.02, 4.9, 0.5, h_, size=20, color=INK, bold=True)
        text(s, 7.8, yy + 0.48, 4.9, 0.9, b_, size=16)
    notes(s, "28,800 of 1,194,393 tenders with bids in 2023-2025 had any state-audit monitoring (query "
             "01c8a1ce-0104-382e-001b-805b020402ae). Auditors must choose where to look, and the evidence that would "
             "help them choose is spread across registers that are not joined by company code.")

    # 3 -------------------------------------------------------------------------------- solution
    s = add(); bg(s, WHITE)
    title(s, "One console, one short list worth checking")
    for i, (h_, b_) in enumerate([
        ("Tender X-ray", "Eight checks on any tender in seconds: prices, links between bidders, enforcement history."),
        ("Company risk", "Who a company bids with, wins from, and how often regulators have acted on similar firms."),
        ("Market screens", "Linked bidders, quiet markets, favoritism and subcontracting across the whole market."),
    ]):
        card(s, 0.7 + i * 4.1, 1.9, 3.8, 3.3, h_, b_, head_size=22, body_size=17)
    box(s, 0.7, 5.55, 11.9, 1.1, "E6F2F3", MSO_SHAPE.ROUNDED_RECTANGLE)
    text(s, 1.0, 5.72, 11.3, 0.8, "Every signal shows how well it held up against later, independent findings, "
         "including the ones that did not.", size=18, color=INK, anchor=MSO_ANCHOR.MIDDLE)
    notes(s, "The product is built and runs on real data (FastAPI and Next.js, bilingual). It is a review aid: "
             "each signal is a reason to look closer, never proof of wrongdoing.")

    # 4 -------------------------------------------------------------------------------- data ecosystem
    s = add(); bg(s, WHITE)
    title(s, "Four public sources, joined for the first time")
    srcs = [("Procurement", "every tender, bid and award"), ("Company registry", "registration, owners, status"),
            ("State auditor", "audit findings on tenders"), ("Competition authority", "bid-rigging decisions")]
    for i, (h_, b_) in enumerate(srcs):
        yy = 1.75 + i * 1.22
        box(s, 0.7, yy, 3.6, 1.0, CARD, MSO_SHAPE.ROUNDED_RECTANGLE)
        text(s, 0.95, yy + 0.13, 3.2, 0.4, h_, size=18, color=INK, bold=True)
        text(s, 0.95, yy + 0.52, 3.2, 0.4, b_, size=14, color=MUTED)
        a = box(s, 4.45, yy + 0.38, 0.9, 0.24, "B8C7CE", MSO_SHAPE.RIGHT_ARROW)
        a.name = f"arrow {i}"
    box(s, 5.5, 2.35, 3.0, 3.0, TEAL, MSO_SHAPE.ROUNDED_RECTANGLE)
    text(s, 5.7, 3.1, 2.6, 1.5, ["Linked", "warehouse"], size=24, color=WHITE, font=HEAD, bold=True, align=PP_ALIGN.CENTER)
    box(s, 8.65, 3.63, 0.9, 0.24, "B8C7CE", MSO_SHAPE.RIGHT_ARROW)
    box(s, 9.7, 2.35, 2.9, 3.0, DARK, MSO_SHAPE.ROUNDED_RECTANGLE)
    text(s, 9.9, 3.1, 2.5, 1.5, ["Integrity", "Console"], size=24, color=WHITE, font=HEAD, bold=True, align=PP_ALIGN.CENTER)
    text(s, 5.5, 5.65, 7.1, 0.9, "Refreshed automatically; each result carries its source and date.", size=16, color=MUTED)
    notes(s, "Bid table: 5.4 million lot bids from 128,225 bidders and 31,831 buyers, December 2019 to April 2026. "
             "Registry: 2,019,044 companies. State auditor: 76,000 monitorings. Competition authority: 6,929 "
             "decisions naming 4,859 company codes. Details in appendix A1.")

    # 5 -------------------------------------------------------------------------------- workflow
    s = add(); bg(s, WHITE)
    title(s, "From raw records to a defensible lead in five steps")
    steps = [("Collect", "pull and refresh the public data"), ("Link", "join by company code, contact and owner"),
             ("Screen", "compute signals on every tender and firm"), ("Test", "check each signal against later findings"),
             ("Explain", "show the evidence and its track record")]
    for i, (h_, b_) in enumerate(steps):
        x = 0.7 + i * 2.45
        box(s, x, 2.2, 2.25, 2.4, CARD if i != 3 else "E6F2F3", MSO_SHAPE.CHEVRON if i else MSO_SHAPE.PENTAGON)
        text(s, x + 0.45, 2.75, 1.5, 0.5, h_, size=19, color=TEAL if i == 3 else INK, bold=True)
        text(s, x + 0.45, 3.25, 1.45, 1.2, b_, size=13)
    text(s, 0.7, 5.3, 11.9, 1.0, "The test step is what makes this different: a signal stays in the product only "
         "with its measured track record next to it.", size=18, color=INK)
    notes(s, "Testing means out-of-time checks: signals built only from data available at the time, scored against "
             "what the state auditor or the competition authority found later.")

    # 6 -------------------------------------------------------------------------------- X-ray
    s = add(); bg(s, WHITE)
    title(s, "The Tender X-ray puts every check on one page")
    picture(s, FIG / "xray_queue_crop.png", 0.7, 1.6, h=5.3)
    text(s, 9.15, 1.75, 3.5, 4.8, [
        [("What an auditor sees", {"bold": True, "color": INK, "size": 19})],
        "Lots where the cheapest bid lost, ranked by the money at stake.",
        "Each check with its own track record.",
        "One click from a tender to the companies, owners and enforcement history behind it."], size=16, space=12)
    notes(s, "Screenshot of the working product (English, 24 November 2026). The right-hand card shows the "
             f"validated figure: an unlawful rejection was found in {s1['rate1']:.1%} of concluded audits of tenders "
             f"with this sign ({s1['k1']} of {s1['n1']:,}), against {s1['rate0']:.2%} without ({s1['k0']} of {s1['n0']:,}).")

    # 7 -------------------------------------------------------------------------------- validation
    s = add(); bg(s, WHITE)
    title(s, "We test every signal against what regulators did later", "and report the ones that fail")
    card(s, 0.7, 2.1, 3.8, 3.9, "Cheapest bid lost", "When the cheapest bid lost, auditors found an unlawful rejection in "
         "1 audit in 16, against about 1 in 1,500 otherwise.", big="Strong", big_color=TEAL)
    card(s, 4.75, 2.1, 3.8, 3.9, "Linked bidders", "Companies sharing a phone or e-mail with a rival were later "
         "sanctioned about three times as often.", big="Moderate", big_color=GOLDC)
    card(s, 8.8, 2.1, 3.8, 3.9, "Risk flags, favoritism", "Most official risk flags, and our own buyer-favoritism flag, "
         "did not predict later findings.", big="Weak", big_color=TERRA)
    notes(s, f"Strong: {s1['k1']} of {s1['n1']:,} vs {s1['k0']} of {s1['n0']:,}, 2020-24 audits. Moderate: forward "
             f"test, ties before 2023, first sanction from 2023: {s3['rate1']:.1%} vs {s3['rate0']:.1%}. Weak: 3 of 48 "
             "official indicator-years above baseline; the buyer-favoritism flag's out-of-time difference is not "
             "significant once buyers are clustered. Appendix A2-A3 has the counts and intervals.")

    # 8 -------------------------------------------------------------------------------- forecast
    s = add(); bg(s, WHITE)
    title(s, "New: forecasting regulatory action for any company")
    picture(s, FIG / "forecast_crop.png", 0.7, 1.55, h=5.4)
    text(s, 8.55, 1.7, 4.1, 5.0, [
        [("Built and validated", {"bold": True, "color": TEAL, "size": 19})],
        "Probability that the competition authority names a company within 3, 6, 12 or 24 months.",
        "Ranks companies well beyond size alone on years it never saw.",
        [("Read the rank, not just the number: ", {"bold": True, "color": INK}),
         ("the level follows how hard the regulator is enforcing.", {})],
        [("Not a probability of guilt.", {"italic": True, "color": MUTED})]], size=15, space=10)
    notes(s, f"Final test (2025 prediction dates, 12 months): ROC AUC {fin['roc_auc']:.2f}; the top 1% of companies "
             f"were named {fin['top1pct']['lift']:.1f} times as often as average. Fresh check on dates never "
             f"evaluated before (Oct 2025, Jan 2026, 6 months): ROC AUC {fresh['roc_auc']:.2f}. Calibration varied "
             "across periods (predicted / observed 0.27 to 2.33), so the product leads with rank. The company "
             "name is cropped from this screenshot. Appendix A4-A5.")

    # 9 -------------------------------------------------------------------------------- applications
    s = add(); bg(s, WHITE)
    title(s, "Who uses it, and for what")
    apps = [("Auditors and regulators", "decide where to send scarce inspectors"),
            ("Funders and donors", "watch the tenders they finance"),
            ("Reconstruction contractors", "vet Ukrainian partners before signing"),
            ("Banks and insurers", "price tender guarantees and supplier risk"),
            ("Compliance teams", "an evidence-based company profile"),
            ("Journalists and NGOs", "start an investigation from a tender ID")]
    for i, (h_, b_) in enumerate(apps):
        x, y = 0.7 + (i % 3) * 4.1, 1.8 + (i // 3) * 2.35
        card(s, x, y, 3.8, 2.05, h_, b_, head_size=19, body_size=16)
    text(s, 0.7, 6.55, 11.9, 0.5, "Validated today: the evidence. Still to prove: willingness to pay, through pilots.",
         size=15, color=MUTED, italic=True)
    notes(s, "Segment ranking and counts are in docs/strategy/market_segments.md. No customer has paid yet; the "
             "commercial value is a hypothesis until a pilot measures time saved and findings per audit.")

    # 10 ------------------------------------------------------------------------------- international
    s = add(); bg(s, WHITE)
    title(s, "The method travels where losing bids are public")
    tiers = [("Ready", TEAL, "Every bid published", "Ukraine, Colombia, Chile"),
             ("Partial", GOLDC, "Some bid detail", "EU notices (bid counts, value ranges)"),
             ("Limited", TERRA, "Award only", "United States, United Kingdom: losing bids not public")]
    for i, (h_, c_, sub_, ex_) in enumerate(tiers):
        x = 0.7 + i * 4.1
        box(s, x, 1.9, 3.8, 0.75, c_, MSO_SHAPE.ROUNDED_RECTANGLE)
        text(s, x, 2.02, 3.8, 0.5, h_, size=22, color=WHITE, bold=True, align=PP_ALIGN.CENTER)
        box(s, x, 2.85, 3.8, 2.6, CARD, MSO_SHAPE.ROUNDED_RECTANGLE)
        text(s, x + 0.3, 3.1, 3.2, 0.5, sub_, size=19, color=INK, bold=True)
        text(s, x + 0.3, 3.7, 3.2, 1.6, ex_, size=16)
    text(s, 0.7, 5.8, 11.9, 0.9, "Each country is its own data and validation project: the checks carry over, the "
         "evidence that they work does not.", size=17, color=INK)
    notes(s, "Bid-level availability is from public documentation (EU eForms BT-710/711, US FPDS 'number of offers', "
             "SECOP II bidder lists, Chile's OCDS API); not every country has been tested hands-on. Appendix A8.")

    # 11 ------------------------------------------------------------------------------- conclusions
    s = add(); bg(s, DARK)
    title(s, "Where we are, and what comes next", dark=True)
    done = ["A working console on real data", "Signals tested against later findings, failures reported",
            "A validated company forecast, ranked by risk"]
    nxt = ["A pilot with an auditor or funder to measure time saved", "A random audit sample to measure true rates",
           "A second country, starting where bids are public"]
    for col, (h_, items, c_) in enumerate([("Done", done, SEA), ("Next", nxt, GOLDC)]):
        x = 0.9 + col * 6.1
        text(s, x, 1.75, 5.5, 0.6, h_, size=24, color=c_, font=HEAD, bold=True)
        for i, it in enumerate(items):
            box(s, x, 2.55 + i * 1.15, 0.2, 0.2, c_, MSO_SHAPE.OVAL)
            text(s, x + 0.45, 2.42 + i * 1.15, 5.0, 1.0, it, size=19, color=WHITE)
    text(s, 0.9, 6.45, 11.5, 0.5, "Every number in this talk is in the appendix, with its denominator and source.",
         size=14, color="8FA0A9", italic=True)
    notes(s, "Close on the honest status: built and validated as evidence; commercially unproven until a pilot.")

    # appendix -------------------------------------------------------------------------
    s = add(); bg(s, DARK)
    text(s, 0.9, 2.6, 11, 1.2, "Technical appendix", size=44, color=WHITE, font=HEAD, bold=True)
    text(s, 0.9, 3.8, 11, 0.8, "Counts, intervals, model diagnostics, methods and corrections", size=20, color="C9D3D8")

    def app_slide(code, t):
        s_ = add(); bg(s_, WHITE)
        text(s_, 0.7, 0.35, 1.2, 0.4, code, size=13, color=TEAL, bold=True)
        text(s_, 0.7, 0.7, 11.9, 0.7, t, size=26, color=INK, font=HEAD, bold=True)
        return s_

    s = app_slide("A1", "Data and coverage (dated tables, reproducible)")
    table(s, 0.7, 1.6, 11.9, ["Source", "Table", "Coverage", "Size"], [
        ["Procurement bids", "MC_V_LOT_BIDS_UNMASKED (5 Nov 2026)", "31 Dec 2019 - 17 Apr 2026", "5,407,083 lot bids; 128,225 bidders; 31,831 buyers"],
        ["Company registry", "MC_EDR_ENTITIES_V20260929", "snapshot 29 Sep 2026", "2,019,044 companies; owners: snapshot only"],
        ["State auditor", "INCOMPLETE_RAW_DOZORRO_MONITORINGS", "2018 - 2026", "76,000 monitorings; specific codes 2020-24 only"],
        ["Competition authority", "MC_AMCU_DECISIONS_V20261029", "24 Apr 2018 - 24 Sep 2026", "6,929 rows; 4,859 codes; 76 undated"],
        ["Audit coverage", "tenders with bids, 2023-25", "", "28,800 of 1,194,393 audited (2.4%)"],
        ["Known gap", "AMCU decisions Jan-Feb 2026", "", "2 and 4 decisions vs 62-234 in nearby months"]],
        [2.2, 3.6, 2.6, 3.5], size=12, row_h=0.5)

    s = app_slide("A2", "Signal validation: exact counts (P11 part 2)")
    s4 = va["S4"]
    table(s, 0.7, 1.6, 11.9, ["Signal", "Outcome", "Flagged", "Not flagged", "Ratio [95% CI]", "Clustered CI"], [
        ["Cheapest bid lost", "unlawful rejection, concluded audits 2020-24", f"{s1['k1']}/{s1['n1']:,} ({s1['rate1']:.1%})",
         f"{s1['k0']}/{s1['n0']:,} ({s1['rate0']:.2%})", f"{s1['ratio']:.1f} [{s1['ratio_ci_katz'][0]:.0f}-{s1['ratio_ci_katz'][1]:.0f}]",
         "buyers: {:.0f}-{:.0f}".format(*va["S1"]["buyer_clustered"]["ratio"])],
        ["Shared contact (pre-2023)", "first AMCU decision 2023+", f"{s3['k1']}/{s3['n1']:,} ({s3['rate1']:.1%})",
         f"{s3['k0']:,}/{s3['n0']:,} ({s3['rate0']:.1%})", f"{s3['ratio']:.2f} [{s3['ratio_ci_katz'][0]:.2f}-{s3['ratio_ci_katz'][1]:.2f}]",
         "decisions: {:.2f}-{:.2f}".format(*s3["decision_clustered"]["ratio"])],
        ["Buyer's favored supplier", "should have rejected winner, next year", f"{s4['buyer']['pooled']['k1']}/{s4['buyer']['pooled']['n1']}",
         f"{s4['buyer']['pooled']['k0']}/{s4['buyer']['pooled']['n0']:,}", f"{s4['buyer']['pooled']['ratio']:.2f}",
         "buyers: {:.2f}-{:.2f}".format(*s4["buyer"]["pooled_clustered"]["ratio"])],
        ["Officer's favored supplier", "same", f"{s4['officer']['pooled']['k1']}/{s4['officer']['pooled']['n1']}",
         f"{s4['officer']['pooled']['k0']}/{s4['officer']['pooled']['n0']}", f"{s4['officer']['pooled']['ratio']:.2f}",
         "officers: {:.2f}-{:.2f}".format(*s4["officer"]["pooled_clustered"]["ratio"])]],
        [2.2, 2.9, 1.7, 1.7, 1.7, 1.7], size=11, row_h=0.55)
    text(s, 0.7, 5.0, 11.9, 1.5, "Earlier materials cited 11.1% (denominator: audits that found any violation) and a "
         "ratio of 114 (live tables); both corrected. The cross-sectional 20.4% vs 1.1% for linked pairs is descriptive "
         "only; predictive claims use the forward test above.", size=13, color=MUTED)

    s = app_slide("A3", "Incremental value among audited tenders (train 2020-22, test 2023-24)")
    s5 = va["S5"]
    rows = []
    for y_, lab in (("viol", "Any violation"), ("ur", "Unlawful rejection"), ("sr", "Should have rejected winner")):
        d = s5[y_]
        rows.append([lab, f"{d['base_rate_test']:.1%}"] + [f"{d[k]['pr_auc']:.3f} / {d[k]['roc_auc']:.2f}" for k in
                                                          [k for k in d if k.startswith("F")]])
    table(s, 0.7, 1.6, 11.9, ["Outcome", "Base", "Basic", "+ official indicators", "+ cheapest lost", "+ our ties, history"],
          rows, [2.6, 0.9, 2.1, 2.1, 2.1, 2.1], size=12, row_h=0.5)
    text(s, 0.7, 3.9, 11.9, 2.4, ["PR-AUC / ROC-AUC on 19,899 test audits. Conditional audit yield, not population screening.",
                                  "Only cheapest-bid-lost adds measurable value (unlawful rejection, PR-AUC +0.024 to +0.044, "
                                  "buyer-clustered). Relationship signals are too rare inside audited tenders to move it.",
                                  "'Should have rejected the winner' is not predictable out of time (AUC below 0.5)."], size=14)

    s = app_slide("A4", "Sanction forecast: design")
    table(s, 0.7, 1.55, 11.9, ["Element", "Choice"], [
        ["Event", "AMCU decision naming the company (decision date; publication and conduct dates not in the data)"],
        ["Population", "companies with a lot bid in the 12 months before each quarterly date, 2021-2026 (22 dates)"],
        ["Features", "12-month windows only: activity, prices, wins, buyers, officers, rivals, contacts, prior decisions (30-day lag), audits"],
        ["Excluded", "owners and status (2026 snapshot), precomputed pair tables, calendar time"],
        ["Sampling", "case-cohort: all ever-sanctioned + fixed 20% of others, weight 5"],
        ["Censoring", "outcomes after a training cutoff are censored, never negative; complete to 31 Aug 2026"],
        ["Models", "Kaplan-Meier, size-only and indicator logit hazards, ridge Cox, LightGBM discrete-time hazard"],
        ["Validation", "rolling folds 2023 and 2024; final 2025; fresh Oct 2025 - Jan 2026; clustered bootstrap"],
        ["Gate", "12-month AUC at least 0.70, beats size (CI above 0), calibration 0.67-1.5, slope 0.7-1.3"]],
        [2.0, 9.9], size=12, row_h=0.47)

    s = app_slide("A5", "Sanction forecast: results and history")
    fa = fr["folds"]
    rowsF = []
    for f_ in ("A", "B", "final"):
        for n_ in ("size only (logit hazard)", "console indicators + size (logit hazard)", chosen):
            m_ = fa[f_]["models"][n_]["by_h"]["12"]
            rowsF.append([f_, n_.replace(" (logit hazard)", "").replace(" (LightGBM hazard)", " LightGBM"),
                          f"{m_['roc_auc']:.3f}", f"{m_['pr_auc']:.3f}", f"{m_['calibration_in_the_large']:.2f}",
                          f"{m_.get('top1pct', {}).get('lift', 0):.1f}x"])
    table(s, 0.7, 1.5, 7.4, ["Fold", "Model (12 months)", "ROC AUC", "PR AUC", "Pred/obs", "Top 1%"], rowsF,
          [0.8, 2.6, 1.0, 1.0, 1.0, 1.0], size=11, row_h=0.4)
    text(s, 8.4, 1.5, 4.3, 5.4, [
        [("Fresh check", {"bold": True, "color": INK})],
        f"Oct 2025 and Jan 2026, 6 months: AUC {fresh['roc_auc']:.2f}; predicted/observed {fresh['calibration_in_the_large']:.2f} "
        "(decisions of Jan-Feb 2026 largely missing from the source).",
        [("Three runs, all kept", {"bold": True, "color": INK})],
        "Run 1: month arithmetic dropped rows at cutoffs (defect). Run 2: features with a longer history at later "
        "dates acted as a calendar clock and inflated linear models (AUC 0.74 to 0.68 once removed). Run 3: fixed "
        "windows; passed the gate. The final fold had been seen in runs 1-2; the fresh check had not."], size=12, space=8)

    s = app_slide("A6", "Money: four different quantities")
    s6 = va["S6"]
    table(s, 0.7, 1.55, 11.9, ["Quantity", "Measured?", "Value"], [
        ["Price gap, never-audited tenders where the cheapest bid lost, a year (2023-25)", "yes", f"₴{s6['unaudited_gap_per_year'] / 1e9:.2f} billion"],
        ["Share of audited flagged gap confirmed as unlawful rejection (2020-24)", "yes", f"{s6['audited_gap_share_pooled']:.1%} (buyer-clustered 3.1-20.8%)"],
        ["Scenario: gap in never-audited tenders like the confirmed ones, a year", "scenario", "₴97-510 million (post-stratified or pooled, x1/4 to x1)"],
        ["Avoidable expenditure", "no", "unavailable"],
        ["Money recovered", "no", "unavailable: DASU records remediation, not amounts"]],
        [6.6, 1.5, 3.8], size=12, row_h=0.55)
    text(s, 0.7, 5.2, 11.9, 1.3, "Earlier versions put ₴140-674 million on the second line's basis and called 26% a "
         "recovery rate; corrected (P11). Extrapolation assumes selection on observables and is not a confidence interval.",
         size=13, color=MUTED)

    s = app_slide("A7", "State-auditor record classes (row level, 76,000 monitorings)")
    table(s, 0.7, 1.55, 8.0, ["Status", "Conclusion", "Violation flag", "Codes", "Rows", "Class"],
          [[r["status"], r["conclusion"], r["violation_occurred"], r["violation_type"], f"{r['n']:,}",
            {"addressed": "violation found", "completed": "violation found", "declined": "no violation found",
             "closed": "no violation found", "active": "in progress", "stopped": "stopped"}.get(r["status"], "")]
           for r in va["S2"]["table"]], [1.2, 1.1, 1.3, 1.1, 1.0, 2.3], size=12, row_h=0.45)
    text(s, 9.0, 1.55, 3.7, 4.5, ["Zero rows where the violation flag and the codes disagree.",
                                  "'No violation found' covers only the stages examined: never shown as cleared.",
                                  "Since 2025 almost every code is 'other'."], size=14, space=10)

    s = app_slide("A8", "Landscape and data abroad (public documentation only)")
    table(s, 0.7, 1.55, 11.9, ["Tool or source", "What it is", "Relation to this work"], [
        ["Prozorro risk indicators (DASU)", "official rule-based flags", "scored here: 3 of 48 indicator-years above baseline"],
        ["BI Prozorro, Clarity, YouControl, Opendatabot", "analytics and company checks (Ukraine)", "different scope; prices not public for some"],
        ["Arachne (EU), ProACT", "EU risk scoring; 19 indicators, 46 countries", "award-level indicators; not validated here"],
        ["Academic screens", "Huber & Imhof 2019; Fazekas & Kocsis 2020", "methods that informed the signals"],
        ["EU eForms BT-710/711", "lowest/highest tender value, number of tenders", "partial bid data, may be withheld"],
        ["US FPDS, UK", "number of offers; losing bids not public", "limited"]],
        [3.6, 4.2, 4.1], size=12, row_h=0.5)

    s = app_slide("A9", "Architecture and reproducibility")
    for i, (h_, b_) in enumerate([("Warehouse", "Snowflake, read-only research tables, dated snapshots"),
                                  ("Pipeline", "Python studies, query IDs logged, fixed seeds and config hashes"),
                                  ("API", "FastAPI, roles and personal-data controls, cached results"),
                                  ("Web", "Next.js, bilingual, evidence exports")]):
        card(s, 0.7 + i * 3.05, 1.7, 2.8, 2.6, h_, b_, head_size=19, body_size=14)
    text(s, 0.7, 4.7, 11.9, 1.8, ["Tests: 21 forecast unit and leakage tests; 43 API unit tests; browser tests for every page.",
                                  "Forecast served from versioned files (model, scores, checksums); the served trees are "
                                  "checked against LightGBM on every build."], size=14, space=8)

    s = app_slide("A10", "Corrections made on 24 November 2026")
    table(s, 0.7, 1.55, 11.9, ["Claim", "Was", "Now"], [
        ["Cheapest bid lost: unlawful rejection", "11.1% of audited tenders", "6.4% of concluded audits (1 in 16)"],
        ["Ratio", "114", "96.5 [31-301]"],
        ["Money", "₴140-674M overpayment; 26% recovered", "₴97-510M scenario of price gap; recovery not measured"],
        ["Linked bidders as a predictor", "20.4% vs 1.1% (cross-sectional)", "9.8% vs 3.3% forward (3.0x)"],
        ["Favored-supplier evidence", "54.6% vs 37.7% (in-sample)", "out of time: not robust (buyers), 28 audits (officers)"],
        ["Audit tile", "concluded, no violation shown as 'watch'", "own class: 'concluded, no violation found'"]],
        [3.6, 4.1, 4.2], size=12, row_h=0.5)
    text(s, 0.7, 5.3, 11.9, 1.0, "Full history: docs/CORRECTIONS.md. Earlier versions are archived, not overwritten.",
         size=13, color=MUTED)

    prs.save(OUT)
    print("saved", OUT, len(prs.slides), "slides")


if __name__ == "__main__":
    build()
