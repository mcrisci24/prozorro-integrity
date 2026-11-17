# © 2026 Mark Crisci. All rights reserved. Proprietary and confidential; see LICENSE.
"""The 17 November 2026 deck: Peter's buyer-steering study (Study A) joined with Mark's work.

Eleven slides in the October deck's style (Cambria titles, Calibri text, teal figures on
light cards, dark title slide). Every figure carries its source and a tag: Peter's numbers
are `reported` unless we reproduced them in the warehouse; ours are from the write-ups
C2 to C21. The case and caveat text lives in CASES below, filled from the checks of
Peter's report (docs/audit/P6_peter_buyer_steering_review.md).

    py -3.12 analysis/run.py build_buyer_steering_deck
"""
from __future__ import annotations

import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parents[1]))
from lib.paths import DELIV  # noqa: E402

from pptx import Presentation
from pptx.chart.data import CategoryChartData
from pptx.dml.color import RGBColor
from pptx.enum.chart import XL_CHART_TYPE, XL_LABEL_POSITION
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Inches, Pt

OUT = DELIV / "Buyer_Steering_Joint_Nov2026.pptx"
FOOT = "Mark Crisci and Peter  ·  Prozorro procurement audit  ·  17 Nov 2026"

DARK, INK, BODY, MUTED = "1C2126", "1C2126", "36454F", "6B7A85"
TEAL, SEA, CARD, STRIP = "028090", "00A896", "F4F6F7", "2A3038"
TERRA, GOLD, WHITE = "B85042", "D9A441", "FFFFFF"
HEAD, TEXT = "Cambria", "Calibri"

SCRIPT_MD = DELIV / "Buyer_Steering_Script_Nov2026.md"
SCRIPT_DOCX = DELIV / "Buyer_Steering_Script_Nov2026.docx"

# Figures checked in the warehouse on 17 Nov 2026 (docs/audit/P6_peter_buyer_steering_review.md).
# "First pass" marks the rebuild of Peter's favoured list, which had no second check.
CASES = {
    "channel_rows": [
        (("A2  Disqualify a cheaper rival", "a lower bid is rejected in an open auction"),
         "10.35%", "12.24%", "rejected\n0.85x",
         "Not seen in our favoured set either: the cheapest bid lost on 25.8% of favoured wins vs 24.5%. "
         "But DASU points the other way: the favourite's own bid should have been rejected, 54.6% vs 37.7%."),
        (("A5  Direct award", "contracts over 200k UAH with no tender"),
         "38.73%", "26.16%", "confirmed\n1.48x",
         "Rebuilding his list gives his gap (1.49x). Within the same buyer it falls to 1.22x, and to 1.08x within "
         "buyer, product group and period. With utilities included it reverses (0.86x)."),
        (("A3  Staged rival", "the losing bidder shares an EDR owner"),
         "0.110%", "0.064%", "confirmed\n1.73x",
         "Holds in direction but rare: 0.2 to 0.4% of favoured lots, almost all before the invasion. Strong at the "
         "pair level: commonly-owned pairs are both ruled against by AMCU 10.1% vs 1.2%."),
    ],
    "channel_source": "Sources: Peter, Study A section 4 (reported); Mark, C16, C21 (reproduced); "
                      "rebuild of Peter's favoured list on 17 Nov (inspected, first pass)",
    "channel_notes": (
        "This is Peter's table of three ways a buyer could steer money, with what our data adds on the right. "
        "Peter compares favoured vendors, those that take at least five times their peer market share, with ordinary "
        "winners. "
        "A2, rejecting a cheaper rival: Peter finds favoured firms gain from it less often, 10.35 against 12.24 percent, "
        "and rejects the channel. Our favoured set shows no difference either. But the next slide shows that evaluation "
        "still matters, in the other direction. One caution: in a first pass, when a cheaper rival did bid, favoured "
        "firms still won about twice as often, 24 against 12 percent. So the rejection depends on how the rate is "
        "measured, and we want to re-run it together. "
        "A5, direct awards: Peter finds 1.48 times. When we rebuild his list we get the same gap, 1.49. But most of it is "
        "which buyers and what they buy. Compare a buyer with itself and it falls to 1.22, and to 1.08 within the same "
        "product group and period. "
        "A3, the staged rival: Peter's 1.73 times holds in direction. It is rare, and almost all of it is before the "
        "invasion. Where it does happen, it is strongly tied to enforcement: when two commonly-owned firms bid against "
        "each other, AMCU has ruled against both eight times as often."),
    "dasu_big": "54.6%",
    "dasu_label": "of audited tenders won by a favoured supplier carry DASU's 'bid should have been rejected', "
                  "vs 37.7% at the same buyers",
    "dasu_sub": "137 of 251; holds by procedure and period (odds ratio 1.84) and by buyer. "
                "'Unlawful rejection' of rivals: 1.6% vs 2.4%",
    "dasu_notes": (
        "This slide is the main thing we add to Peter's A2 result. There are two ways bid evaluation can help a "
        "favourite. Way one: reject a cheaper rival. Way two: accept the favourite's own bid when it should have been "
        "rejected. "
        "Peter tested way one and did not find it for favoured firms. We agree. "
        "But DASU, the state audit service, codes what it finds. On tenders won by a supplier we flag as favoured, DASU "
        "found that the winning bid should have been rejected in 54.6 percent of its audits, 137 of 251. At the same "
        "buyers, for other suppliers, it is 37.7 percent. The gap holds within procedure type and period, odds ratio "
        "1.84, and it does not come from two or three buyers. DASU's finding that rivals were unlawfully rejected shows "
        "no gap at all, 1.6 against 2.4 percent. "
        "DASU picks tenders it already suspects, so the levels are high everywhere. What matters is the gap. "
        "So Peter's A2 and our DASU result fit together: the evaluation is bent, but by leniency towards the favourite, "
        "not by harshness towards rivals."),
    "a5_rows": [
        ("It is mostly between buyers.", "Rebuilding his list gives his gap, 1.49x. Within the same buyer it falls to "
                                         "1.22x; within buyer, product group and period, 1.08x."),
        ("Utilities reverse it.", "Heat, water and power are bought by negotiation from the only supplier. "
                                  "Include them and the ratio is 0.86x."),
        ("The pair-level signal is real.", "36.7% of our favoured pairs also got a 200k+ direct award from that buyer, "
                                           "vs 19.6% of comparable pairs. Case A is one such award."),
    ],
    "a5_gap": 1.12,
    "a5_takeaway": "Direct awards do carry money to favoured firms. But most of the 1.48x is which buyers and what they buy: "
                   "compare a buyer with itself before calling it a back door.",
    "a5_source": "Sources: Peter, Study A (A5, reported); Mark, C16 favoured pairs (reproduced); rebuild of Peter's "
                 "favoured list on 17 Nov (inspected, first pass)",
    "a5_notes": (
        "Direct awards are Peter's strongest result, and the headline reproduces. When we rebuild his favoured list "
        "from his description, favoured vendors get 38.5 percent of their large contracts without a tender, against "
        "25.9 percent. That is his 1.48 times. "
        "Two cautions before calling it a back door. First, the gap is mostly between buyers. Some buyers use direct "
        "awards a lot, for good or bad reasons, and those buyers also have concentrated suppliers. Inside the same "
        "buyer the ratio is 1.22, and inside the same buyer, product group and period it is 1.08. "
        "Second, utilities. A school buys heat from the one heat company, by negotiation, and that company takes all of "
        "the school's heat money. That is a natural monopoly, not favouritism. Leave utilities in and the ratio "
        "reverses, 0.86. "
        "Our own data does show the pair-level link: when we flag a supplier as favoured at a buyer, that buyer also gave "
        "it a large direct award in 36.7 percent of cases, against 19.6 percent for comparable pairs. Case A, two slides "
        "on, is one of those. "
        "These rebuild figures are a first pass made today; we want to run them on Peter's own list."),
    "a3_note": "Rare and pre-war. Peter's interval treats each lot as independent, but in our favoured set 30 of 34 "
               "linked lots sit in two tenders. On a rebuild of his list it is 1.55x before the invasion and about "
               "1x after. Linked rivals touch 0.2 to 0.4% of favoured lots.",
    "a3_notes": (
        "Here the two studies agree most strongly, from opposite ends. "
        "On the left is my evidence on staged competition. Pairs of firms that keep bidding against each other share a "
        "registered owner 24 times as often as randomly paired firms. 60 percent of the lots they share have only the "
        "two of them. When the two share an owner, AMCU, the competition authority, has already ruled against both "
        "firms in 10.1 percent of pairs, against 1.2 percent. And company pairs that share a phone number or email: "
        "20.4 percent, against 1.1. "
        "On the right is Peter's A3: a favoured winner's losing rival shares an owner 1.73 times as often. "
        "Two cautions. It is rare, a fraction of a percent of favoured lots, so favouritism does not mostly run through "
        "it. And it clusters: in our favoured set 30 of the 34 linked lots are in just two tenders, so the confidence "
        "interval, which treats every lot as independent, is too narrow. "
        "The point to take away: when staged competition happens it is strongly tied to enforcement. It is worth "
        "checking on every tender, and it is cheap to check."),
    "case_a": {
        "title": "Case A is Marhanets, driven by one contract",
        "subtitle": "Code 02142359 is the education department of Marhanets City Council (Dnipropetrovsk region), not Mykolaiv",
        "peter": [("82.0%", "of 392.3M UAH (real, Dec-2021 prices) awarded directly"),
                  ("45.2%", "to one vendor, 42459279: 177.4M UAH"),
                  ("~70%", "to the top two vendors"),
                  ("+4,738", "excess concentration above regional peers")],
        "ours": [("84.4%", "of 434.6M UAH (nominal, 2017 to 2025) direct or negotiated: his headline holds"),
                 ("53.7%", "is one direct contract: 233.2M UAH, Dec 2023, repair of Lyceum No. 11, to BK Profizhytlobud"),
                 ("190.1M", "more to the same firm in 2023, emergency direct contracts from the town's water utility"),
                 ("DASU", "found a pricing violation on the lyceum contract, since corrected. AMCU decision 830-r names the firm")],
        "row_gap": 0.92,
        "verdict": "partly reproduced",
        "source": "Sources: Peter, Study A section 5 (reported); Mark, GOLD tenders, EDR, DASU and AMCU tables, 17 Nov (inspected)",
        "notes": (
            "Peter's Case A has the right code and the wrong city. EDRPOU 02142359 is the education department of "
            "Marhanets, a town in Dnipropetrovsk region. Mykolaiv's education department is a different code, and its "
            "figures look nothing like this: 41 percent direct, and nothing paid to this vendor. "
            "For Marhanets, Peter's headline holds. About 84 percent of the money went without a competitive tender. "
            "But the concentration comes from one contract: 233 million hryvnia, December 2023, the capital repair of "
            "Lyceum number 11, awarded directly to a construction firm, BK Profizhytlobud. That one contract is more than "
            "half of everything this buyer spent in eight years. Take it out and the top supplier is the heat company, "
            "with under a quarter. "
            "Peter did not report the part that matters more. Six months earlier, the town's water utility gave the same "
            "firm 190 million in emergency direct contracts to restore a water main. Before 2023 the firm did small jobs "
            "for housing co-ops in Dnipro. In 2023 it got 423 million from two bodies in one town, and nothing since. "
            "DASU did audit the lyceum contract and found a pricing violation, since corrected. AMCU has one decision "
            "naming the firm, from November 2025. "
            "Wartime rules allowed emergency works to be bought directly, so this may be lawful. It is a lead for an "
            "auditor, not a finding of wrongdoing."),
    },
    "case_b": {
        "title": "Case B: one linked pair, about 24x, not 100x",
        "subtitle": "Oliivka village council, Zhytomyr district (04348409): the signal is two firms that share a signatory",
        "peter": [("100%", "of procedures are formal open tenders"),
                  ("5.77%", "of competitive duels: the losing rival shares EDR directors or addresses with the winner"),
                  ("~100x", "the national baseline of 0.06%")],
        "ours": [("92%", "of its 2,178 procedures in 2018 to 2025 were direct or negotiated, not open tenders"),
                 ("0 of 24", "two-bidder lots link the rivals under our rules; 1 if two council-owned enterprises count"),
                 ("7 of 90", "contested lots had VKF Urartu and PP Yevrobud-9, which share a signatory: about 24x the national rate"),
                 ("17", "buyers where that pair bid together, 16 of them in Zhytomyr region")],
        "row_gap": 0.92,
        "big_size": 24,
        "verdict": "partly reproduced",
        "source": "Sources: Peter, Study A section 5 (reported); Mark, lot bids, EDR owners and signers, 17 Nov (inspected)",
        "notes": (
            "Case B is a village council near Zhytomyr. Peter reports that in 5.77 percent of its two-bidder contests the "
            "loser shared a director or an address with the winner, about 100 times the national rate. "
            "We tested twelve versions of that definition and none gives 5.77 percent or 100 times. "
            "Taking 'duel' literally, two bidders on a lot, Oliivka has 24 of them, and under our rules none links the "
            "rivals. The one that links without the rules is two enterprises the council itself owns. "
            "Taking every contested lot, 7 of 90 had the same two firms, VKF Urartu and PP Yevrobud-9. They share "
            "a signatory, a person authorised to sign for both firms, though she is not the head or a founder of either. "
            "That is about 24 times the national rate: still high, but a quarter of Peter's figure. "
            "Two more corrections. The council is not 100 percent open tenders: 92 percent of its procedures were direct "
            "or negotiated. And the pair is not local to this one council: they bid together at 17 buyers, 16 of them in "
            "Zhytomyr region. That makes it a pair to look at, across the region, rather than a village to look at. "
            "A shared signatory is a lead for AMCU, not proof of collusion."),
    },
    "closing_line": "Two lenses agree on where to look: local buyers, linked rivals, and evaluation that favours the favourite. "
                    "Both case studies need their corrected figures before they are cited.",
    "closing_notes": (
        "To close, four things we would tell AMCU and DASU. "
        "One. Check the bidders before the award. Shared owners, phones and emails between rivals on the same lot are "
        "cheap to check and strongly tied to past enforcement. The Tender X-ray in our dashboard runs that check and "
        "seven others on any tender. "
        "Two. Review direct awards against peers, the way Peter does, but compare a buyer with itself and leave the "
        "utilities out. "
        "Three. When auditing, ask whether the winning bid met the rules, not only whether rivals were rejected. That is "
        "where DASU's own findings concentrate. "
        "Four. Every flag is a reason to look, never proof. DASU audits tenders it already suspects, and secret defence "
        "purchases are not in the data at all. "
        "Peter and I came at this from opposite sides, and we agree on where to look. Before either case study is cited, "
        "it needs the corrected figures: Marhanets, not Mykolaiv, and about 24 times, not 100. "
        "Thank you. We are happy to take questions."),
}
SCRIPT: list[tuple[int, str, str]] = []


def rgb(h):
    return RGBColor.from_string(h)


def box(slide, x, y, w, h, fill=None, shape=MSO_SHAPE.RECTANGLE, name=None):
    s = slide.shapes.add_shape(shape, Inches(x), Inches(y), Inches(w), Inches(h))
    if fill:
        s.fill.solid(); s.fill.fore_color.rgb = rgb(fill)
    else:
        s.fill.background()
    s.line.fill.background()
    s.shadow.inherit = False
    if shape == MSO_SHAPE.ROUNDED_RECTANGLE:
        s.adjustments[0] = 0.06
    if name:
        s.name = name
    return s


def text(slide, x, y, w, h, paras, size=16, color=BODY, font=TEXT, bold=False, italic=False,
         align=PP_ALIGN.LEFT, anchor=MSO_ANCHOR.TOP, space_after=6, name=None):
    """paras: str, or list of paragraphs; a paragraph is str or list of (text, {opts}) runs."""
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    if name:
        tb.name = name
    tf = tb.text_frame
    tf.word_wrap = True
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    tf.vertical_anchor = anchor
    if isinstance(paras, str):
        paras = [paras]
    for i, p in enumerate(paras):
        para = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        para.alignment = align
        para.space_after = Pt(space_after)
        runs = [(p, {})] if isinstance(p, str) else p
        for t, o in runs:
            r = para.add_run()
            r.text = t
            f = r.font
            f.name = o.get("font", font)
            f.size = Pt(o.get("size", size))
            f.bold = o.get("bold", bold)
            f.italic = o.get("italic", italic)
            f.color.rgb = rgb(o.get("color", color))
    return tb


def title(slide, t):
    text(slide, 0.7, 0.42, 11.9, 0.85, t, size=32, color=INK, font=HEAD, bold=True, anchor=MSO_ANCHOR.MIDDLE,
         name="Title")


def footer(slide, n, source=None):
    text(slide, 0.7, 6.98, 9.5, 0.3, FOOT, size=10, color=MUTED, name="Footer")
    text(slide, 12.0, 6.98, 0.63, 0.3, str(n), size=10, color=MUTED, align=PP_ALIGN.RIGHT, name="Slide number")
    if source:
        text(slide, 0.7, 6.62, 11.9, 0.3, source, size=10, color=MUTED, italic=True, name="Sources")


def notes(slide, t, heading=None):
    """Speaker notes, also collected into the word-for-word script."""
    slide.notes_slide.notes_text_frame.text = t
    head = heading
    if head is None:
        for sh in slide.shapes:
            if sh.name == "Title" and sh.has_text_frame:
                head = sh.text_frame.text
                break
    SCRIPT.append((len(SCRIPT) + 1, head or "", t))


def stat_card(slide, x, y, w, h, big, label, sub, big_color=TEAL):
    box(slide, x, y, w, h, CARD, MSO_SHAPE.ROUNDED_RECTANGLE)
    text(slide, x + 0.3, y + 0.22, w - 0.6, 0.8, big, size=40, color=big_color, font=HEAD, bold=True)
    text(slide, x + 0.3, y + 1.08, w - 0.6, h - 1.55, label, size=15, color=BODY)
    text(slide, x + 0.3, y + h - 0.42, w - 0.6, 0.3, sub, size=10.5, color=MUTED, italic=True)


def dot_rows(slide, x, y, w, rows, gap=0.62, size=16):
    for i, (lead, rest) in enumerate(rows):
        yy = y + i * gap
        box(slide, x, yy + 0.09, 0.17, 0.17, TEAL, MSO_SHAPE.OVAL)
        text(slide, x + 0.4, yy, w - 0.4, gap, [[(lead + "  ", {"bold": True, "color": INK}), (rest, {})]], size=size)


def tag(slide, x, y, label, color):
    s = box(slide, x, y, 1.25, 0.3, None, MSO_SHAPE.ROUNDED_RECTANGLE)
    s.line.color.rgb = rgb(color); s.line.width = Pt(1)
    s.adjustments[0] = 0.5
    text(slide, x, y + 0.035, 1.25, 0.25, label, size=10, color=color, bold=True, align=PP_ALIGN.CENTER)


def build() -> None:
    prs = Presentation()
    prs.slide_width, prs.slide_height = Inches(13.333), Inches(7.5)
    blank = prs.slide_layouts[6]
    n = 0

    def new():
        nonlocal n
        n += 1
        return prs.slides.add_slide(blank)

    # 1 -------------------------------------------------------------- title
    s = new()
    box(s, 0, 0, 13.333, 7.5, DARK)
    text(s, 0.7, 2.0, 11.5, 1.6, "Who steers public money, and how", size=46, color=WHITE, font=HEAD, bold=True,
         anchor=MSO_ANCHOR.BOTTOM)
    text(s, 0.7, 3.75, 11.5, 0.5, "Buyer favouritism and staged competition in Prozorro: two studies, one picture",
         size=20, color=SEA)
    text(s, 0.7, 4.35, 11.5, 0.4, [[("Mark Crisci and Peter", {"bold": True, "color": WHITE}),
                                    ("   ·   17 November 2026   ·   New College of Florida", {"color": SEA})]], size=16)
    box(s, 0.7, 5.25, 11.93, 0.95, STRIP, MSO_SHAPE.ROUNDED_RECTANGLE)
    text(s, 1.05, 5.25, 11.4, 0.95, "27.75M awards      208,287 buyer-years      150,994 recurring bidder pairs      "
         "188 commonly-owned pairs      AMCU and DASU outcomes", size=15, color=WHITE, anchor=MSO_ANCHOR.MIDDLE)
    notes(s, "Good afternoon. Today Peter and I are presenting two studies of Ukraine's public procurement system, "
             "Prozorro, that look at the same market from opposite sides. "
             "Peter's study looks at buyers: does a public body send far more of its money to one supplier than "
             "similar bodies nearby do? My work looks at the bidders: who bids against whom, and are they really "
             "rivals, or the same people under two names? "
             "Between us that is 27.75 million awards, over 200,000 buyer-years, 150,000 pairs of firms that keep "
             "meeting in the same tenders, and the outcomes of the two bodies that enforce the rules: AMCU, the "
             "competition authority, and DASU, the state audit service. "
             "One rule for the whole talk: every flag here is a reason to look closer, never proof that anyone did "
             "anything wrong.", heading="Title: Who steers public money, and how")

    # 2 -------------------------------------------------------------- two lenses
    s = new()
    title(s, "Two studies, one tender, opposite sides")
    for i, (who, q, rows, col) in enumerate([
        ("Peter  ·  Study A: the buyer",
         "Does a buyer send far more money to one supplier than its regional peers do?",
         [("Data", "27.75M awards, 208,287 buyer-years, 2018 to 2025"),
          ("Expectation", "neighbouring buyers in the same sector, volume-adjusted"),
          ("Favoured vendor", "5x or more the peer market share (FDR q < 0.05)")], TEAL),
        ("Mark  ·  C2 to C21: the bidders",
         "Who bids against whom, and are they really rivals?",
         [("Data", "every competitive lot 2019 to 2026, the company register, bid contacts"),
          ("Expectation", "the supplier's own record at other buyers and officers"),
          ("Checked against", "AMCU bid-rigging decisions and DASU audit findings")], SEA)]):
        x = 0.7 + i * 6.12
        box(s, x, 1.55, 5.81, 4.55, CARD, MSO_SHAPE.ROUNDED_RECTANGLE)
        text(s, x + 0.35, 1.8, 5.1, 0.45, who, size=20, color=col, font=HEAD, bold=True)
        text(s, x + 0.35, 2.35, 5.1, 0.9, q, size=17, color=INK, italic=True)
        for j, (lead, rest) in enumerate(rows):
            text(s, x + 0.35, 3.45 + j * 0.85, 5.1, 0.8, [[(lead, {"bold": True, "color": INK, "size": 13})], [(rest, {})]],
                 size=15, space_after=2)
    text(s, 0.7, 6.22, 11.9, 0.35, "Different data, different definitions. Where they agree, the result is stronger than either alone.",
         size=15, color=TEAL, italic=True)
    footer(s, n)
    notes(s, "Here are the two studies side by side. "
             "Peter asks whether a buyer sends far more money to one supplier than its regional peers do. He compares "
             "each buyer with neighbouring buyers in the same sector, adjusts for how much it buys, and calls a vendor "
             "favoured when it takes at least five times its peer market share. "
             "I ask who bids against whom. I start from every competitive lot, link the bidders through the company "
             "register and the phone numbers and emails they give in their bids, and check what I find against AMCU's "
             "bid-rigging decisions and DASU's audit findings. "
             "The two were built independently, on different definitions. So where they agree, the result is "
             "stronger than either one alone, and where they disagree, that tells us what to check next.")

    # 3 -------------------------------------------------------------- concentration is not proof
    s = new()
    title(s, "Concentration on its own is not a red flag")
    for i, (big, lab, sub) in enumerate([
        ("2,067", "median buyer HHI, all channels, by real value", "Peter, Study A  ·  reported"),
        ("39.5%", "of buyer-years are above the 2,500 antitrust line", "Peter, Study A  ·  reported"),
        ("35%", "median share of the buyer's largest supplier", "Peter, Study A  ·  reported")]):
        stat_card(s, 0.7 + i * 4.08, 1.5, 3.77, 2.15, big, lab, sub)
    text(s, 0.7, 3.95, 11.9, 0.45, "Why not just flag the concentrated buyers?", size=20, color=INK, font=HEAD, bold=True)
    dot_rows(s, 0.7, 4.55, 11.9, [
        ("Natural monopolies.", "A hospital buys gas from the only pipeline; 100% to one supplier is infrastructure."),
        ("Small buyers.", "A village school buying four times a year looks concentrated by chance."),
        ("Both studies agree.", "In my data 279 of the 290 buyers with a favoured supplier are not concentrated at all. "
                                "The test against an expectation finds favouritism; the raw share mostly finds small markets.")],
        gap=0.6, size=15)
    footer(s, n, "Sources: Peter, Study A section 1 (reported); Mark, C16 section A (reproduced)")
    notes(s, "Peter starts by describing the whole market. The median buyer has an HHI, a standard measure of "
             "concentration, of 2,067. 39.5 percent of buyer-years are above 2,500, the line US antitrust agencies use "
             "for a highly concentrated market. The median buyer gives 35 percent of its money to its largest supplier. "
             "That sounds alarming, but concentration on its own is not a red flag. A hospital buys gas from the only "
             "pipeline. A village school buying four times a year will look concentrated by chance. "
             "My data says the same thing from the other side: of the 290 buyers where I find a favoured supplier, "
             "279 are not concentrated at all. "
             "So neither of us flags a buyer for being concentrated. We flag it for being concentrated beyond what we "
             "would expect, and that is what the rest of the talk is about.")

    # 4 -------------------------------------------------------------- channel table
    s = new()
    title(s, "How do buyers steer? Peter's three channel tests")
    cols = [("Channel", 3.3), ("Favoured", 1.25), ("Ordinary", 1.25), ("Peter", 1.55), ("What our data adds", 4.55)]
    x0, y0 = 0.7, 1.45
    xx = x0
    for c, w in cols:
        text(s, xx + 0.15, y0, w - 0.2, 0.4, c, size=13, color=MUTED, bold=True)
        xx += w
    rows = CASES["channel_rows"]
    for r_i, row in enumerate(rows):
        yy = y0 + 0.5 + r_i * 1.45
        box(s, x0, yy, sum(w for _, w in cols), 1.3, CARD if r_i % 2 == 0 else WHITE, MSO_SHAPE.ROUNDED_RECTANGLE)
        xx = x0
        for (c, w), v in zip(cols, row):
            if c == "Channel":
                text(s, xx + 0.15, yy + 0.15, w - 0.3, 1.0, [[(v[0], {"bold": True, "color": INK})], [(v[1], {"size": 12, "color": MUTED})]],
                     size=15, space_after=2)
            elif c == "Peter":
                text(s, xx + 0.1, yy + 0.15, w - 0.2, 1.0, v, size=14, bold=True,
                     color=TERRA if v.startswith("rejected") else TEAL)
            elif c == "What our data adds":
                text(s, xx + 0.1, yy + 0.12, w - 0.2, 1.1, v, size=12.5, color=BODY)
            else:
                text(s, xx + 0.1, yy + 0.15, w - 0.2, 1.0, v, size=18, font=HEAD, bold=True, color=INK)
            xx += w
    footer(s, n, CASES["channel_source"])
    notes(s, CASES["channel_notes"])

    # 5 -------------------------------------------------------------- evaluation runs both ways
    s = new()
    title(s, "Bid evaluation bends towards the favourite")
    for i, (head, body, big, lab, sub, col) in enumerate([
        ("Way 1: reject a cheaper rival", "The favourite wins at a higher price.", "99%",
         "of DASU 'unlawful rejection' findings were on tenders where the cheapest bid lost (2.0x)",
         "Peter (A2): favoured firms gain from this LESS often, 10.35% vs 12.24%", TERRA),
        ("Way 2: accept the favourite's bid", "Its bid should have been rejected and was not.", CASES["dasu_big"],
         CASES["dasu_label"], CASES["dasu_sub"], TEAL)]):
        x = 0.7 + i * 6.12
        box(s, x, 1.5, 5.81, 4.25, CARD, MSO_SHAPE.ROUNDED_RECTANGLE)
        text(s, x + 0.35, 1.72, 5.1, 0.45, head, size=20, color=INK, font=HEAD, bold=True)
        text(s, x + 0.35, 2.22, 5.1, 0.4, body, size=15, color=BODY, italic=True)
        text(s, x + 0.35, 2.8, 5.1, 0.9, big, size=44, color=col, font=HEAD, bold=True)
        text(s, x + 0.35, 3.75, 5.1, 1.1, lab, size=15, color=BODY)
        text(s, x + 0.35, 4.95, 5.1, 0.7, sub, size=12, color=MUTED, italic=True)
    text(s, 0.7, 5.95, 11.9, 0.6, "Peter's A2 finds no sign of Way 1 for favoured firms. DASU's findings point to Way 2. Together: "
         "steering does pass through bid evaluation, as leniency towards the favourite, not harshness towards rivals.",
         size=14, color=TEAL, italic=True)
    footer(s, n, "Sources: Mark, C16 B and C21 (reproduced); Peter, Study A section 4 (reported). DASU audits tenders it already suspects, so the gaps matter, not the levels.")
    notes(s, CASES["dasu_notes"])

    # 6 -------------------------------------------------------------- direct awards
    s = new()
    title(s, "Direct awards: Peter's strongest, two cautions")
    stat_card(s, 0.7, 1.5, 4.2, 2.6, "1.48x", "Favoured vendors' share of contracts over 200k UAH awarded without a tender: 38.73% vs 26.16%",
              "Peter, Study A (A5)  ·  reported")
    text(s, 5.3, 1.5, 7.3, 0.45, "Before reading it as a back door", size=20, color=INK, font=HEAD, bold=True)
    dot_rows(s, 5.3, 2.1, 7.3, CASES["a5_rows"], gap=CASES.get("a5_gap", 0.95), size=14)
    text(s, 0.7, 5.75, 11.9, 0.7, CASES["a5_takeaway"], size=15, color=TEAL, italic=True)
    footer(s, n, CASES["a5_source"])
    notes(s, CASES["a5_notes"])

    # 7 -------------------------------------------------------------- staged competition
    s = new()
    title(s, "Staged competition: rivals with a shared owner")
    for i, (big, lab, sub) in enumerate([
        ("24x", "Recurring co-bidders share a registered owner more often than randomly paired firms", "Mark, C2  ·  p = 1.5e-91"),
        ("60%", "of their shared lots have only the two of them, against 15.4% for other pairs", "Mark, C5  ·  p = 7.5e-18"),
        ("8.4x", "Both firms ruled against by AMCU: 10.1% of the 188 pairs vs 1.2%", "Mark, C2  ·  p = 3.0e-12"),
        ("20.4%", "of firms sharing a phone or email: both ruled against, vs 1.1%", "Mark, C17  ·  p = 3e-28")]):
        stat_card(s, 0.7 + (i % 2) * 3.55, 1.45 + (i // 2) * 2.45, 3.3, 2.25, big, lab, sub)
    box(s, 8.0, 1.45, 4.63, 4.7, CARD, MSO_SHAPE.ROUNDED_RECTANGLE)
    text(s, 8.3, 1.65, 4.1, 0.45, "Peter's A3", size=20, color=INK, font=HEAD, bold=True)
    text(s, 8.3, 2.15, 4.1, 0.8, "1.73x", size=40, color=TEAL, font=HEAD, bold=True)
    text(s, 8.3, 2.95, 4.1, 1.0, "losing rival shares an EDR owner with a favoured winner: 0.110% vs 0.064% of auctions (95% CI 1.03 to 2.91)",
         size=14, color=BODY)
    text(s, 8.3, 4.05, 4.1, 2.0, CASES["a3_note"], size=13, color=BODY, italic=True)
    footer(s, n, "Sources: Mark, C2, C5, C17 (reproduced); Peter, Study A section 4 (reported)")
    notes(s, CASES["a3_notes"])

    # 8 -------------------------------------------------------------- where
    s = new()
    title(s, "Where: local buyers, Zhytomyr, army supply")
    cd = CategoryChartData()
    cd.categories = ["Central ministries", "Municipal enterprises, hospitals", "City councils, municipal depts"]
    cd.add_series("Excess HHI above peers", (365, 1181, 1228))
    gf = s.shapes.add_chart(XL_CHART_TYPE.BAR_CLUSTERED, Inches(0.7), Inches(1.5), Inches(6.3), Inches(4.0), cd)
    ch = gf.chart
    ch.has_title = True
    ch.chart_title.text_frame.text = "Excess concentration above regional peers (Peter)"
    ch.chart_title.text_frame.paragraphs[0].runs[0].font.size = Pt(14)
    ch.chart_title.text_frame.paragraphs[0].runs[0].font.bold = True
    ch.chart_title.text_frame.paragraphs[0].runs[0].font.color.rgb = rgb(INK)
    ch.has_legend = False
    pl = ch.plots[0]
    pl.gap_width = 60
    pl.has_data_labels = True
    pl.data_labels.number_format = '"+"#,##0'
    pl.data_labels.number_format_is_linked = False
    pl.data_labels.position = XL_LABEL_POSITION.OUTSIDE_END
    pl.data_labels.font.size = Pt(13); pl.data_labels.font.color.rgb = rgb(INK)
    for i, pt in enumerate(pl.series[0].points):
        pt.format.fill.solid(); pt.format.fill.fore_color.rgb = rgb(MUTED if i == 0 else TEAL)
    ch.value_axis.visible = False
    ch.value_axis.has_major_gridlines = False
    ch.category_axis.tick_labels.font.size = Pt(13)
    ch.category_axis.tick_labels.font.color.rgb = rgb(BODY)
    ch.category_axis.format.line.fill.background()
    text(s, 0.7, 5.6, 6.3, 0.6, "City councils and municipal departments: 3.4x the excess of central ministries", size=14,
         color=TEAL, italic=True)
    dot_rows(s, 7.5, 1.6, 5.1, [
        ("Zhytomyr region", "has 4.3x its share of lots contested by commonly-owned pairs (Mark, C16). Case B is there."),
        ("Army supply", "In wartime, linked bidders concentrate in clothing and kit (3.4x) and food (2.2x) (Mark, C19)."),
        ("Defence", "Sanctioned firms win inside their exclusion window 2.6x as often as in other industries (Mark, C19)."),
        ("Unseen", "Secret wartime defence purchases are not published, so none of this covers them.")], gap=1.05, size=15)
    footer(s, n, "Sources: Peter, Study A section 5 (reported); Mark, C16, C19 (reproduced)")
    notes(s, "Where does it happen? Both studies point local. "
             "On the left is Peter's excess concentration, how far a buyer's concentration sits above its regional "
             "peers. Central ministries are lowest, at 365. Municipal enterprises and hospitals are at 1,181, and city "
             "councils and municipal departments at 1,228, 3.4 times the ministries. Peter's reading is that ministries "
             "face more scrutiny. "
             "On the right, my data. Lots contested by commonly-owned pairs are 4.3 times over-represented in Zhytomyr "
             "region, and Peter's Case B is there. In wartime, linked bidders concentrate in army clothing and kit and "
             "in food. And firms on the sanctions list keep winning inside their exclusion window 2.6 times as often in "
             "defence as in other industries. "
             "One limit applies to all of this: secret wartime defence purchases are not published, so none of our "
             "numbers covers them.")

    # 9, 10 ---------------------------------------------------------- the two cases
    for key in ("case_a", "case_b"):
        c = CASES[key]
        s = new()
        title(s, c["title"])
        text(s, 0.7, 1.32, 11.9, 0.4, c["subtitle"], size=15, color=MUTED, italic=True)
        for i, (head, items, col) in enumerate([("What Peter reports", c["peter"], MUTED), ("What we found in the data", c["ours"], TEAL)]):
            x = 0.7 + i * 6.12
            box(s, x, 1.9, 5.81, 4.55, CARD, MSO_SHAPE.ROUNDED_RECTANGLE)
            text(s, x + 0.35, 2.1, 5.1, 0.45, head, size=19, color=col, font=HEAD, bold=True)
            for j, (big, lab) in enumerate(items):
                yy = 2.7 + j * c.get("row_gap", 1.2)
                text(s, x + 0.35, yy, 1.85, 1.0, big, size=c.get("big_size", 26), color=col if i else INK, font=HEAD, bold=True)
                text(s, x + 2.25, yy + 0.04, 3.25, 1.15, lab, size=13.5, color=BODY)
        tag(s, 11.38, 1.35, c["verdict"], TEAL if c["verdict"] == "reproduced" else (GOLD if "partly" in c["verdict"] else TERRA))
        footer(s, n, c["source"])
        notes(s, c["notes"])

    # 11 ------------------------------------------------------------- what to do
    s = new()
    box(s, 0, 0, 13.333, 7.5, DARK)
    text(s, 0.7, 0.5, 11.9, 0.85, "What we would tell AMCU and DASU", size=34, color=WHITE, font=HEAD, bold=True,
         anchor=MSO_ANCHOR.MIDDLE)
    for i, (lead, rest) in enumerate([
        ("Check the bidders before the award.", "Shared owners, phones and emails between rivals on one lot (A3). "
                                               "The Tender X-ray runs this and seven other checks on any tender."),
        ("Review direct awards against peers.", "Flag buyers whose direct-award money goes to one supplier far beyond "
                                                "what neighbouring buyers do (A5), excluding utilities."),
        ("Audit whether the winning bid met the rules,", "not only whether rivals were rejected (A2). That is where DASU's "
                                                         "findings concentrate."),
        ("Treat every flag as a reason to look.", "Patterns, not proof. DASU audits tenders it already suspects; "
                                                   "secret defence purchases are unseen.")]):
        yy = 1.65 + i * 1.12
        box(s, 0.7, yy + 0.1, 0.17, 0.17, SEA, MSO_SHAPE.OVAL)
        text(s, 1.1, yy, 11.4, 1.0, [[(lead + " ", {"bold": True, "color": WHITE}), (rest, {"color": "D5DADD"})]], size=17)
    text(s, 0.7, 6.2, 11.9, 0.35, CASES["closing_line"], size=13, color=SEA, italic=True)
    text(s, 0.7, 6.98, 11.9, 0.3, "© 2026 Mark Crisci for the bidder-side analyses, methods and tools. Study A is Peter's work.  "
         "·  " + str(n), size=10, color="8A949C")
    notes(s, CASES["closing_notes"], heading="What we would tell AMCU and DASU")

    OUT.parent.mkdir(parents=True, exist_ok=True)
    prs.save(OUT)
    print(f"wrote {OUT}  ({n} slides)")
    write_script()


def write_script() -> None:
    """The speaker notes as a word-for-word script, in Markdown and Word."""
    words = sum(len(t.split()) for _, _, t in SCRIPT)
    lines = ["# Who steers public money, and how: presentation script", "",
             "Mark Crisci and Peter · 17 November 2026 · goes with `Buyer_Steering_Joint_Nov2026.pptx`", "",
             f"About {words:,} words, roughly {round(words / 140)} minutes at a steady pace, before questions. "
             "Each section is one slide; read it as written. The same text is in the slide notes.", "",
             "Peter's figures are as he reported them. Where we checked them in the warehouse, the slide says so. "
             "The rebuild of Peter's favoured list (slides 4, 6 and 7) is a first pass made on 17 November and has "
             "not been double-checked.", "", "---", ""]
    for i, head, t in SCRIPT:
        lines += [f"## Slide {i}. {head}", "", t, ""]
    lines += ["---", "", "© 2026 Mark Crisci for the bidder-side analyses, methods and tools. Study A is Peter's work."]
    SCRIPT_MD.write_text("\n".join(lines), encoding="utf-8")
    print(f"wrote {SCRIPT_MD}  ({words:,} words)")
    try:
        from build_methods_docx import build as md_to_docx
        md_to_docx(SCRIPT_MD, SCRIPT_DOCX)
    except Exception as e:  # the deck is the deliverable; the Word copy is a convenience
        print(f"  Word copy not written: {e}")


if __name__ == "__main__":
    build()
