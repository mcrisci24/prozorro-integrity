# © 2026 Mark Crisci. All rights reserved. Proprietary and confidential; see LICENSE.
"""Word write-up: the professor's questions from meeting 1, answered or scoped.

Numbers come from data/edr/registry_existence_test.py, docs/cartel/C2 and C4, and the AMCU
register rebuild. Questions are quoted from Ukraine Project meeting 1_transcript.txt.
"""
from __future__ import annotations

import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parents[2]))
from lib.plain_docx import plainify  # noqa: E402
from lib.paths import AMCU, DASU, EDR, REF, DOCS, DELIV  # noqa: E402


from pathlib import Path

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor

OUT = DELIV / "Professor_Questions_Status_Mark_Crisci_v4.docx"

INK = RGBColor(0x00, 0x00, 0x00)
GREY = RGBColor(0x00, 0x00, 0x00)
GREEN = RGBColor(0x00, 0x00, 0x00)
AMBER = RGBColor(0x00, 0x00, 0x00)
RED = RGBColor(0x00, 0x00, 0x00)

STATUS = {
    "answered": ("ANSWERED", GREEN),
    "partly": ("PARTLY ANSWERED", AMBER),
    "running": ("IN PROGRESS", AMBER),
    "blocked": ("NEEDS DATA WE DO NOT HAVE", RED),
    "notdata": ("NOT A DATA QUESTION", GREY),
}


def shade(cell, hexcolor):
    return  # plain documents: no cell shading
    el = OxmlElement("w:shd")
    el.set(qn("w:val"), "clear")
    el.set(qn("w:fill"), hexcolor)
    cell._tc.get_or_add_tcPr().append(el)


def setup(doc):
    s = doc.sections[0]
    s.page_width, s.page_height = Inches(8.5), Inches(11)
    s.left_margin = s.right_margin = Inches(0.95)
    s.top_margin = s.bottom_margin = Inches(0.85)
    n = doc.styles["Normal"]
    n.font.name = "Times New Roman"
    n.font.size = Pt(10.5)
    n.font.color.rgb = INK
    n.paragraph_format.space_after = Pt(8)
    n.paragraph_format.line_spacing = 1.12
    for name, size, before in (("Heading 1", 15, 20), ("Heading 2", 12, 16),
                               ("Heading 3", 10.5, 12)):
        st = doc.styles[name]
        st.font.name = "Times New Roman"
        st.font.size = Pt(size)
        st.font.bold = True
        st.font.color.rgb = INK
        st.paragraph_format.space_before = Pt(before)
        st.paragraph_format.space_after = Pt(4)
        st.paragraph_format.keep_with_next = True


def para(doc, text="", bold=False, italic=False, size=None, color=None,
         space_after=None, style=None, indent=None):
    p = doc.add_paragraph(style=style)
    if text:
        r = p.add_run(text)
        r.bold, r.italic = bold, italic
        if size:
            r.font.size = Pt(size)
        if color:
            r.font.color.rgb = color
    if space_after is not None:
        p.paragraph_format.space_after = Pt(space_after)
    if indent is not None:
        p.paragraph_format.left_indent = Inches(indent)
    return p


def rich(doc, parts, space_after=None, indent=None, style=None):
    p = doc.add_paragraph(style=style)
    for item in parts:
        text, bold = item[0], item[1]
        r = p.add_run(text)
        r.bold = bold
        if len(item) > 2 and item[2]:
            r.font.color.rgb = item[2]
    if space_after is not None:
        p.paragraph_format.space_after = Pt(space_after)
    if indent is not None:
        p.paragraph_format.left_indent = Inches(indent)
    return p


def bullet(doc, parts):
    if isinstance(parts, str):
        parts = [(parts, False)]
    p = rich(doc, parts, space_after=4, style="List Bullet")
    p.paragraph_format.left_indent = Inches(0.3)
    return p


def quote(doc, text):
    p = para(doc, text, italic=True, size=10, color=GREY, space_after=8, indent=0.3)
    return p


def question(doc, num, title, status):
    label, color = STATUS[status]
    p = doc.add_paragraph()
    p.style = doc.styles["Heading 2"]
    r = p.add_run(f"Q{num}. {title}")
    r.bold = True
    s = doc.add_paragraph()
    s.paragraph_format.space_before = Pt(0)
    s.paragraph_format.space_after = Pt(6)
    rr = s.add_run(label)
    rr.bold = True
    rr.font.size = Pt(8.5)
    rr.font.color.rgb = color


def table(doc, headers, rows, widths, fontsize=9):
    t = doc.add_table(rows=1, cols=len(headers))
    t.style = "Table Grid"
    t.alignment = WD_TABLE_ALIGNMENT.LEFT
    t.autofit = False
    for i, w in enumerate(widths):
        t.columns[i].width = Inches(w)
    for i, h in enumerate(headers):
        c = t.rows[0].cells[i]
        c.width = Inches(widths[i])
        shade(c, "EFEFEF")
        pr = c.paragraphs[0]
        pr.paragraph_format.space_before = Pt(2)
        pr.paragraph_format.space_after = Pt(2)
        run = pr.add_run(h)
        run.bold = True
        run.font.size = Pt(fontsize)
    for row in rows:
        cells = t.add_row().cells
        for i, v in enumerate(row):
            cells[i].width = Inches(widths[i])
            pr = cells[i].paragraphs[0]
            pr.paragraph_format.space_before = Pt(2)
            pr.paragraph_format.space_after = Pt(2)
            txt = str(v)
            b = txt.startswith("*")
            run = pr.add_run(txt.lstrip("*"))
            run.bold = b
            run.font.size = Pt(fontsize)
    doc.add_paragraph().paragraph_format.space_after = Pt(4)
    return t


def build():
    doc = Document()
    setup(doc)

    para(doc, "Shadow bidding: the questions from our meeting", size=19, bold=True,
         space_after=2)
    para(doc, "What I could answer with the data we have, and what is left",
         size=12, color=GREY, space_after=2)
    para(doc, "Mark Crisci  |  13 October 2026", size=9.5, color=GREY, space_after=14)

    para(doc, "Summary")
    doc.paragraphs[-1].style = doc.styles["Heading 1"]
    para(doc,
         "You asked us to pick one type of corruption, work out exactly what data it needs, and "
         "drill into it. I took shadow bidding and went through the questions you raised. Nine "
         "of them are listed below.")
    rich(doc, [("The short version: ", False),
               ("most of them can be answered with data we already have, and the central one, "
                "company ownership, is data you thought we probably could not get", True),
               (". I went and got it. The state company register is 2,019,044 firms with "
                "registration dates and legal status, plus 6,262,548 founder, director and "
                "beneficial-owner records. All of it is public and on disk.", False)])
    rich(doc, [("Two answers are uncomfortable. ", False),
               ("There is no population of fictitious unregistered bidders to find", True),
               (": 98.8% of the legal entities bidding on Prozorro are in the state register. "
                "And for ", False),
               ("29.5% of the firms AMCU has sanctioned, every registry test you proposed is "
                "structurally impossible", True),
               (", because they are sole traders and sole traders are not companies.", False)])

    table(doc,
          ["#", "Question", "Status"],
          [["1", "Why do shadow bidders do it? What is the advantage?",
            "Not a data question"],
           ["2", "Are the shadow companies real legal entities or fictitious?", "*Answered"],
           ["3", "Is unregistered automatically fictitious?", "*Answered"],
           ["4", "Can you bid on Prozorro without being a registered company?",
            "Partly answered"],
           ["5", "Did they register shortly before the contract?", "*Answered: no"],
           ["6", "Have these companies ever done anything? Any revenue?", "Partly answered"],
           ["7", "Do the same rings of companies bid together repeatedly?", "*Answered: yes, 24x"],
           ["8", "Do the bidders share officers? Can we even get that data?", "*Answered"],
           ["9", "Restrictive or tailored specification wording", "Partly answered"]],
          [0.35, 4.45, 1.8])

    # ------------------------------------------------------- ownership panel
    para(doc, "READ THIS FIRST: what ownership data we have, and what we do not")
    doc.paragraphs[-1].style = doc.styles["Heading 1"]
    rich(doc, [("This is the question you asked, and it is the one that keeps getting turned "
                "around. ", False),
               ("We have the ownership data.", True),
               (" The gap is somewhere else entirely.", False)])

    para(doc, "What we have", bold=True, space_after=4)
    para(doc,
         "The Ministry of Justice Unified State Register, published on data.gov.ua under an "
         "open licence. No permission, no cost. I pulled and parsed it.", space_after=6)
    table(doc,
          ["File", "Contents", "Size"],
          [["edr_entities.csv",
            "One row per legal entity: 8-digit EDRPOU, registration date, legal status, name",
            "*2,019,044 firms"],
           ["edr_owners.csv", "One row per person attached to a firm",
            "*6,262,548 records over 1,831,389 firms"]],
          [1.5, 3.1, 2.0])
    table(doc,
          ["Role", "Records"],
          [["Founder", "2,921,252"],
           ["Signer (the director who can sign for the firm)", "2,533,495"],
           ["Declared beneficial owner", "807,801"]],
          [4.3, 2.3])
    rich(doc, [("This is the data you said we probably could not get. It is what the 6.0 to 6.6 "
                "times external validation is built on, and it is what let me answer your "
                "\"are these real companies\" question with ", False),
               ("98.82%", True),
               (" rather than a shrug.", False)])

    para(doc, "What we do not have, and cannot get", bold=True, space_after=4)
    para(doc,
         "Prozorro bidders carry one of two identifier types, and only one of them is a "
         "company.", space_after=6)
    table(doc,
          ["Identifier", "Who", "Share of bidders", "Found in the register"],
          [["8-digit EDRPOU", "Legal entity", "about 64%", "*98.82%"],
           ["10-digit RNOKPP", "Sole trader, a natural person", "about 36%", "*0%"]],
          [1.5, 2.3, 1.4, 1.4])
    rich(doc, [("The sole-trader file exists and I parsed it. ", False),
               ("It carries no identifier column at all.", True),
               (" Names, addresses and activity codes, but no RNOKPP, because an RNOKPP is a "
                "person's tax number and the open-data release strips personal data.", False)])
    rich(doc, [("There is also a conceptual reason this will never be rich. ", False),
               ("A sole trader has no ownership structure, because the person is the business.",
                True),
               (" Even with the identifier we would gain an existence check and a registration "
                "date, not founders or beneficial owners. There is nothing to share with "
                "another firm.", False)])

    para(doc, "Why it matters more than it sounds", bold=True, space_after=4)
    rich(doc, [("29.5% of the firms AMCU has sanctioned for bid rigging are sole traders", True),
               (", 1,434 of 4,859. The excluded group is not a random slice, it is concentrated "
                "in exactly the population we are trying to predict. For that 29.5% we cannot "
                "confirm the entity exists, cannot get a registration date, cannot check "
                "whether it has been dissolved, and cannot link it to another bidder by shared "
                "owner.", False)])

    para(doc, "What is not blocked, which is the important half", bold=True, space_after=4)
    rich(doc, [("Sole traders are fully visible in Prozorro itself.", True),
               (" Everything behavioural works on the whole population: how often they bid, "
                "what they bid, who they bid against, whether they win, how their prices relate "
                "to the buyer's estimate, submission timing, repeated co-bidding. So this is a "
                "split, not a hole.", False)])
    table(doc,
          ["Kind of test", "Coverage"],
          [["Behavioural, from Prozorro alone", "*100% of bidders"],
           ["Registry existence, status, registration date", "about 64%, legal entities only"],
           ["Shared-owner linking", "61.8% of scored firms"]],
          [4.0, 2.6])
    para(doc,
         "Three consequences for the write-up. Any registry-based screen systematically misses "
         "sole traders, who are over-represented among the firms the regulator actually "
         "catches, and that belongs in the limitations in those words. The ownership validation "
         "speaks to roughly two thirds of the market rather than all of it. And if we want the "
         "sole-trader third covered, it needs either a non-public data agreement with the "
         "Ministry of Justice or the tax authority, or a behavioural-only screen built "
         "deliberately without registry features. The second is free and we should probably "
         "build it.")

    # ------------------------------------------------------------------ Q1
    para(doc, "The questions")
    doc.paragraphs[-1].style = doc.styles["Heading 1"]

    question(doc, 1, "Why do shadow bidders do it?", "notdata")
    quote(doc, "\"It would be good to nail down just a little bit more about what the "
               "advantage is. So why the shadow bidders are doing what they're doing. Is this "
               "driven primarily by the fact that if they only get a single bid then they are "
               "forced to retract it, or is it because they're forced to more widely advertise "
               "it, which could then bring in legitimate competition?\"")
    para(doc,
         "This is an institutional question, not a data question. It turns on what Prozorro's "
         "rules actually require when a tender attracts one bid, and the data cannot tell us "
         "the rule, only the behaviour. It needs the procurement regulations or Anna.")
    rich(doc, [("What the data can do is test the two mechanisms against each other once we "
                "know the rule. If a single bid forces retraction, we should see cancelled "
                "single-bid tenders reappear as near-identical relisted tenders. If it forces "
                "wider advertising, we should see single-bid tenders extended rather than "
                "cancelled. ", False),
               ("Both are measurable from the data we already have", True),
               (", so the moment the rule is confirmed this becomes a one-day test.", False)])

    # ------------------------------------------------------------------ Q2
    question(doc, 2, "Are the shadow companies real legal entities, or fictitious?", "answered")
    quote(doc, "\"I wonder if these other companies actually exist as legal entities ... Is "
               "there a way to find out whether or not a company is actually a real company? "
               "Are there fictitious companies that are actually bidding?\"")
    para(doc,
         "Yes, there is a way: the Ministry of Justice state register, which I pulled and "
         "parsed. It holds 2,019,044 firms. I joined every scored firm to it.")
    table(doc,
          ["", "Firms", "Share"],
          [["Legal entities (8-digit EDRPOU) found in the register", "37,386", "*98.82%"],
           ["Legal entities NOT found", "446", "1.18%"],
           ["Sole traders (10-digit) found", "1", "0.00%"]],
          [3.9, 1.3, 1.4])
    rich(doc, [("So the answer is that the bidders are real. ", False),
               ("There is essentially no population of fictitious unregistered companies "
                "bidding on Prozorro", True),
               (". The 1.18% that do not match are a rounding error and are at least partly "
                "identifier noise rather than phantom firms.", False)])
    para(doc,
         "I also checked whether the firms our model ranks highest are the suspicious ones on "
         "this measure. They are the opposite, and strongly so.")
    table(doc,
          ["Score decile", "In the register", "Dissolved or in liquidation",
           "Median age at the test date"],
          [["1 (lowest)", "98.09%", "9.36%", "13.3 years"],
           ["5", "98.62%", "6.14%", "10.9 years"],
           ["10 (highest)", "*99.36%", "*3.81%", "*8.6 years"],
           ["Spearman with decile", "+0.976", "-0.915", "-1.000"],
           ["p", "< 0.0001", "0.0002", "< 0.0001"]],
          [1.6, 1.4, 2.0, 1.6])
    para(doc,
         "High-scoring firms are more likely to be properly registered and less likely to be "
         "dissolved, both with near-perfect rank correlation. If the model were picking up "
         "paper companies, this would run the other way. It does tell us they are younger, "
         "which is the one part of the shadow-company picture that survives, and Q5 follows "
         "that up.")

    # ------------------------------------------------------------------ Q3
    question(doc, 3, "Is unregistered automatically fictitious?", "answered")
    quote(doc, "\"There's another question. Is unregistered automatically fictitious? Could "
               "you have a company that's not registered, they haven't done all their "
               "paperwork, but they're still a company?\"")
    rich(doc, [("No, and this turns out to be the most consequential answer of the nine. ", False),
               ("Absent from the company register means 'is a sole trader', not 'is "
                "fictitious'", True),
               (". A sole trader, a FOP in Ukraine, is a person trading under their own name. "
                "There is no company record and no ownership structure, exactly as you "
                "described with sole proprietorships in the US.", False)])
    para(doc, "That matters a great deal for this project:")
    bullet(doc, [("29.5% of the firms AMCU has sanctioned for bid rigging are sole traders", True),
                 (", 1,434 of 4,859.", False)])
    bullet(doc, [("36% of the scored population are sole traders", False)])
    bullet(doc, [("The FOP open-data file carries no identifier column at all", True),
                 (", so they cannot be joined to anything, verified, dated, or linked by "
                  "shared owner. This is not a gap we can close with effort; the data does not "
                  "exist publicly.", False)])
    rich(doc, [("So for roughly a third of the known positives, ", False),
               ("every registry-based test in this document is structurally unavailable", True),
               (". That needs to be stated as a limitation in anything we publish, and it also "
                "means any registry-based screen will systematically miss sole traders, who "
                "are over-represented among the firms the regulator actually catches.", False)])

    # ------------------------------------------------------------------ Q4
    question(doc, 4, "Can you bid on Prozorro without being a registered company?", "partly")
    quote(doc, "\"I guess the first step there would be to check whether you can make a bid on "
               "Prozorro if you're not a registered company ... In which case you at least have "
               "to register with the government.\"")
    para(doc,
         "Empirically, yes you can, in the sense that sole traders bid constantly and they are "
         "not registered companies. They are 36% of the bidding population. Someone in the "
         "meeting said you must be registered somewhere, just not in Russia, Iran or North "
         "Korea, and the data is consistent with that: everyone bidding carries either an "
         "8-digit company code or a 10-digit personal tax number.")
    para(doc,
         "What is still open is the formal rule, which the data cannot give us. Confirming it "
         "needs the Prozorro documentation. It is worth confirming because it decides whether "
         "the 1.18% unmatched legal entities in Q2 are a data-quality artefact or something "
         "real.")

    # ------------------------------------------------------------------ Q5
    question(doc, 5, "Did they register shortly before the contract?", "answered")
    quote(doc, "\"If a company registered two months before the contract, or a month before, "
               "or a week before, we could see that, and that would indicate more likelihood of "
               "shadowing.\"")
    rich(doc, [("This one is finished, and the answer is no. ", False),
               ("At none of the thresholds you named is registering shortly before bidding a "
                "red flag", True),
               (". It also turned out to be a trap, which is the more useful part.", False)])

    para(doc, "The result that looks like confirmation, and is wrong", bold=True, space_after=4)
    para(doc,
         "Across all legal entities, the median gap from registration to first bid is 2,215 days "
         "for sanctioned firms against 2,977 for the rest, Mann-Whitney p = 0.00000000018. "
         "Sanctioned firms appear to start bidding two years sooner. That is an artefact.",
         space_after=6)
    rich(doc, [("The bid window opens on 2019-12-31, so for any firm registered before then we "
                "see its first bid ", False),
               ("inside the window", True),
               (", not its first bid ever. Older firms therefore get mechanically longer gaps, "
                "and sanctioned firms are younger: 8.8 years against 10.6. The finding is the "
                "age difference wearing a different hat.", False)])

    para(doc, "The uncensored test, which is the real one", bold=True, space_after=4)
    para(doc,
         "Restricting to firms registered after the window opened, where we observe the true "
         "gap:", space_after=6)
    table(doc,
          ["Days from registration to first bid", "Sanctioned (n = 111)",
           "Never sanctioned (n = 2,679)"],
          [["25th percentile", "72", "66"],
           ["Median", "*133", "*145"],
           ["75th percentile", "229", "271"],
           ["Mann-Whitney p", "*0.78", ""]],
          [2.6, 2.0, 2.05])
    para(doc,
         "No difference. Firms that register and start bidding soon after are simply new "
         "entrants to the market.")

    para(doc, "Every threshold you named", bold=True, space_after=4)
    table(doc,
          ["Threshold", "Sanctioned", "Never", "Ratio", "Flagged", "Precision", "p"],
          [["1 week", "*0.00%", "0.03%", "*0.00x", "12", "0.00%", "1.0"],
           ["1 month", "0.39%", "0.67%", "*0.59x", "246", "2.03%", "0.29"],
           ["2 months", "1.96%", "1.72%", "1.14x", "646", "3.87%", "0.51"],
           ["6 months", "7.23%", "5.28%", "*1.37x", "1,997", "4.61%", "*0.0035"],
           ["1 year", "11.94%", "9.74%", "1.23x", "3,665", "4.15%", "0.011"],
           ["2 years", "20.50%", "18.18%", "1.13x", "6,816", "3.83%", "0.039"]],
          [0.95, 1.1, 0.85, 0.75, 0.85, 1.0, 0.75], fontsize=8.5)
    para(doc, "Base rate among these firms: 3.41%.", size=9, color=GREY, space_after=8)
    bullet(doc, [("Not one sanctioned firm registered within a week of its first bid.", True),
                 (" Zero of the 12 flagged.", False)])
    bullet(doc, [("At one month the effect runs backwards", True),
                 (": sanctioned firms are less likely to be flagged than everyone else.",
                  False)])
    bullet(doc, [("Only 6 months clears significance, at 1.37 times and precision 4.61% against "
                  "a 3.41% base. That is a lift of 1.35, and six months is not \"shortly before "
                  "the contract\".", False)])

    para(doc, "And it adds nothing the model does not already have", bold=True, space_after=4)
    table(doc,
          ["", ""],
          [["Correlation between the 6-month flag and the model score", "*r = +0.027"],
           ["Flagged but outside the model's top decile", "1,721 firms"],
           ["Of those, sanctioned", "*3.72% against a 3.41% base rate"]],
          [3.8, 2.8])
    rich(doc, [("So the rule does not work, and I think it is worth a sentence in the paper "
                "anyway, because it is exactly the kind of plausible red flag that gets adopted "
                "without testing. The censored version of the same analysis produces a p of "
                "0.00000000018, and someone would have believed it.", False)])

    # ------------------------------------------------------------------ Q6
    question(doc, 6, "Have these companies ever done anything? Any revenue?", "partly")
    quote(doc, "\"You might ask whether or not some of these other shadow companies have ever "
               "done anything. Like if they've ever built anything. Do they have any revenues "
               "ever?\"")
    para(doc,
         "Revenue itself is not in any data we hold. It is not in Prozorro and not in the basic "
         "company register. Ukraine publishes financial statements separately and we would have "
         "to acquire that, which I have not done.")
    para(doc,
         "What I can test is the procurement version of the same idea: firms that bid "
         "repeatedly and never win anything, which is what a pure decoy bidder would look like.")
    table(doc,
          ["", "Firms", "Of those, sanctioned"],
          [["Never won in the window (of 58,156)", "9,289 (16.0%)", ""],
           ["Persistent losers: 10+ bids, zero wins", "1,282 (2.20%)", "3.35%"],
           ["Base rate for comparison", "", "2.98%"]],
          [3.3, 1.7, 1.6])
    rich(doc, [("This is close to a dead end, and it is worth saying so. ", False),
               ("Persistent losers are barely more likely to be sanctioned than anyone else", True),
               (", 3.35% against a 2.98% base rate. 99.0% of them are properly registered and "
                "only 2.6% are dissolved. They look like real firms that are simply not "
                "competitive, not decoys. And the share of firms that never win actually ",
                False),
               ("falls", True),
               (" as our model's score rises.", False)])

    # ------------------------------------------------------------------ Q7
    question(doc, 7, "Do the same rings of companies bid together repeatedly?", "answered")
    quote(doc, "\"These shadow bidders are going to use the same companies over and over again "
               "... if you've seen the same companies constantly, like the same ring of "
               "companies always submitting bids together ... now it could be because they're "
               "fierce competitors, but it could also be because they're colluding.\"")
    para(doc,
         "You flagged the confound yourself, and it is the right one: repeated co-bidding is "
         "equally consistent with two firms being genuine rivals in a thin market. So the test "
         "has to be repeated co-bidding combined with something that competition would not "
         "explain, and shared ownership is that something.")
    rich(doc, [("The answer is yes, by a factor of 24. ", True),
               ("Across the screen window there are ", False),
               ("775,076 pairs", True),
               (" of in-scope firms that bid on at least one of the same lots, 265,882 that met "
                "on two or more, and ", False),
               ("150,994 that met on three or more", True),
               (", spanning 38,691 distinct firms. Joining those recurring pairs to the "
                "6,262,548-record ownership layer:", False)])
    table(doc,
          ["National cap on the owner name", "Recurring pairs", "Share an owner",
           "Random pairs, same firms", "Ratio"],
          [["None", "90,085 usable", "*0.546%", "0.022%", "*24.3x"],
           ["Name on 50 firms or fewer", "80,592", "*0.342%", "0.002%", "*195x"],
           ["Name on 10 firms or fewer", "73,083", "*0.257%", "0.000%", "no control hits"]],
          [2.0, 1.3, 1.15, 1.45, 0.9])
    para(doc,
         "Fisher exact p = 1.5e-91. The control is the part that matters, and it is built "
         "around the confound you raised. I ran two. The first is random pairs drawn from all "
         "60,996 firms that cleared the screen. The second re-pairs the ring firms themselves "
         "at random, which holds the firm population fixed and breaks only the co-bidding "
         "structure, so the result cannot be explained by ring firms simply being busier and "
         "better documented. The effect survives it.")
    para(doc,
         "The name-collision cap from the ownership work was applied throughout. It cuts the "
         "numerator roughly in half, 492 pairs down to 188, while cutting the control to zero. "
         "That is the direction you want: common names were inflating both sides, and removing "
         "them sharpens the result rather than dissolving it.")
    rich(doc, [("Four caveats that belong in any write-up of this. ", True),
               ("First, 99.45% of recurring pairs show no shared owner at all, so this is a "
                "strong signal when present, not a common feature of repeat co-bidding. "
                "Second, only 90,085 of 150,994 pairs have both firms in the register, and "
                "sole traders have no founder records, so the dropouts are not random. Third, "
                "the dose response is weak and not monotonic: 0.48% at exactly three shared "
                "lots, 0.64% at six to nine, back to 0.54% above ten. If shared ownership "
                "drove repeat co-bidding you would expect it to keep climbing. Fourth, the "
                "largest pair shares 12,162 lots, which is framework-agreement structure "
                "rather than 12,162 competitive encounters, so pair counts rank and do not "
                "count.", False)])
    para(doc,
         "What it says is that recurring co-bidding and shared ownership are strongly "
         "associated, which is the mechanical precondition for the bid-rotation story. What it "
         "does not say is that these pairs colluded. Common ownership between two bidders on "
         "the same lot is a disclosure and competition-law question in its own right, "
         "independent of whether anything was rigged, and the register cannot tell a holding "
         "structure from a cartel.")
    rich(doc, [("I have now read the 188 pairs that survive the strictest cap, and a tenth "
                "of them are already adjudicated. ", True),
               ("Both firms are in the AMCU bid-rigging register in 10.11% of them, against "
                "1.21% across all 150,994 recurring pairs, an 8.4-fold enrichment at "
                "p = 2.8e-12. Either firm being sanctioned is not enrichment at all, 20.21% "
                "against a 16.63% base rate, p = 0.20, which is what you would expect from "
                "sanctioned firms being active bidders. It is specifically BOTH firms, which "
                "is what a bid-rigging case between two parties looks like, and it comes "
                "from a register the screen never saw.", False)])
    para(doc,
         "Reading them also changes the answer to your question as you asked it. These are "
         "pairs, not rings. Over the pair graph there are 179 connected groups: 172 are a "
         "single pair of firms, five are groups of three, two are groups of four. The largest "
         "cluster in the whole set is four firms. 78% of the pairs have names that share a "
         "token, so they are openly related rather than concealed. The 42 that look unrelated "
         "are the ones worth reading, and ten of those put a public body opposite a private "
         "firm, including two regional state road enterprises, a district hospital with a "
         "private laboratory, and a municipal single-customer service sharing a person with a "
         "firm it co-bids against.")
    para(doc,
         "One number to keep in view: 188 is 0.12% of 150,994 recurring pairs. It is a small "
         "high-purity set, not a map of the market.")

    # ------------------------------------------------------------------ Q8
    question(doc, 8, "Do the bidders share officers, and can we even get that data?", "answered")
    quote(doc, "\"That requires that you're actually able to identify, for a given company, who "
               "those people are. And so now that's getting into data that you probably don't "
               "have. But then there's this massive question, what can you get to?\"")
    rich(doc, [("We can get to it. ", True),
               ("I pulled the full ownership layer of the state register: ", False),
               ("6,262,548 records across 1,831,389 firms", True),
               (", split into 2,921,252 founders, 2,533,495 signing directors and 807,801 "
                "declared beneficial owners. Public, open-licence, no permission needed.",
                False)])
    para(doc,
         "This became the paper's main external validation, because the models have never seen "
         "ownership data. The test asks whether the firms our model ranks highest are more "
         "interlinked by shared owners than the firms it ranks low.")
    table(doc,
          ["", "Shared-owner density, top decile vs the middle"],
          [["All scored firms", "*6.0 to 6.6 times"],
           ["Firms AMCU has never sanctioned (n = 36,111)", "*6.0 to 6.6 times"],
           ["The model variant that uses no identity features at all", "*6.46 times"]],
          [3.9, 2.7])
    rich(doc, [("The result holds among firms the regulator has never touched, which is the "
                "point: it is not just re-describing who AMCU already caught. ", False),
               ("This is the single most useful thing that came out of the questions you "
                "raised", True),
               (", and it replaces a validation in the paper that turned out to run backwards.",
                False)])
    para(doc,
         "The caveat is Q3 again. Coverage is 61.8% of scored firms, sole traders cannot be "
         "joined, and sole traders are 29.5% of the sanctioned firms.")

    # ------------------------------------------------------------------ Q9
    question(doc, 9, "Restrictive or tailored specification wording", "partly")
    quote(doc, "\"They're not allowed to ask for Duracell batteries legally. They have to say "
               "Duracell batteries or equivalent. And sometimes, maybe 12% of the time, they "
               "forget ... this pillow has to reinflate in 0.5 seconds, otherwise you can't get "
               "the hospital contract.\"")
    para(doc,
         "This is a separate corruption type from shadow bidding and it needs the tender text, "
         "not the bid structure. Three things are true about where it stands.")
    bullet(doc, [("The prototype screens exist but three of the five were badly miscalibrated, "
                  "firing on 98%, 0.07% and 0.01% of documents. I rewrote them and the "
                  "corrected versions are committed with tests.", False)])
    bullet(doc, [("The text itself was the blocker and may no longer be. Matt's harvester has "
                  "now pulled the original tender JSON with descriptions, plus audit reports "
                  "and tender documentation. That needs checking before anyone plans work "
                  "around it.", False)])
    bullet(doc, [("Validation needs a Ukrainian reader. A keyword screen cannot tell a genuine "
                  "technical requirement from a tailored one, and that judgement is exactly "
                  "what Anna is for.", False)])

    # ------------------------------------------------------- 5 November meeting
    question(doc, 10, "Does a contracting officer favour one company beyond what you "
                      "would expect? (5 November)", "answered")
    para(doc,
         "Done at the level of the buyer, the government body or state company, because "
         "now also per named officer (below). The baseline is the supplier's own record "
         "at every other buyer, adjusted for how many bidders each lot had, so small "
         "markets are not punished. 371 of 39,582 buyer-supplier relationships (0.9%, at "
         "291 buyers) are favoured: at least twice the expected wins, false-discovery rate "
         "under 1%.")
    bullet(doc, [("It does not line up with AMCU ", True),
                 ("(0.9% vs 0.9%, p = 0.71), which judges bidders.", False)])
    bullet(doc, [("It does line up with DASU, ", True),
                 ("which audits buyers. When DASU audits a tender won by the favoured "
                  "supplier and records codes, it finds that a bid which should have been "
                  "rejected was not in 54.6% of cases, against 37.6% for other winners at "
                  "the same buyers (1.45x, p = 2e-7). Full write-up: C16.", False)])

    para(doc,
         "At the officer level (the contact person Prozorro publishes on each tender): 161 "
         "favoured officer-supplier relationships at 137 officers, 70 of them invisible at "
         "buyer level; DASU 54.5% vs 41.7% (p = 0.01). When an officer moves buyer (same "
         "name and phone), the suppliers they used start winning there 17.7% of the time, "
         "against 12.5% for the old buyer's other suppliers (p = 3e-4).")

    question(doc, 11, "How spread out is each buyer's business? (5 November)", "answered")
    para(doc,
         "For the 10,096 buyers with 20 or more contested awarded lots, the top supplier "
         "holds a median 11.5% of them, and only 81 (0.8%) give it half or more. "
         "Concentration mostly reflects small markets: 36.8% where 6 to 20 firms ever bid, "
         "8.3% where over 100 do. Concentrated is not the same as favoured: 279 of the 290 "
         "buyers with a favoured supplier look spread out on this measure, which is why the "
         "favouritism test above, not the raw share, is the useful tool. DASU agrees at "
         "every level: tenders won by a buyer's biggest supplier more often carry that "
         "finding (pooled odds ratio 1.32, p = 3e-9).")

    # ------------------------------------------------------------------ data
    para(doc, "What we have, and what we would have to go and get")
    doc.paragraphs[-1].style = doc.styles["Heading 1"]
    para(doc,
         "You asked whether we needed to acquire additional data or could do this with what we "
         "have. This is the answer in one table.")
    table(doc,
          ["Data", "Status", "Answers"],
          [["State company register: 2,019,044 firms, registration date, legal status",
            "*Have it", "Q2, Q3, Q5"],
           ["Ownership: 6,262,548 founder, director and beneficial-owner records",
            "*Have it", "Q7, Q8"],
           ["Prozorro bids, awards and co-bidding structure", "*Have it", "Q6, Q7, Q5"],
           ["AMCU sanctions register, 267 of 267 snapshots", "*Have it", "all of them"],
           ["Tender descriptions and specification documents",
            "Probably have it now, needs checking", "Q9"],
           ["Sole trader (FOP) identifiers",
            "Does not exist publicly", "blocks Q2, Q3, Q5, Q7, Q8 for 29.5% of positives"],
           ["Company financial statements and revenue",
            "Would have to acquire", "Q6 properly"],
           ["Prozorro rules on single-bid tenders", "Documentation, not data", "Q1, Q4"]],
          [3.1, 1.75, 1.75])

    # ------------------------------------------------------------------ next
    para(doc, "What I am doing next")
    doc.paragraphs[-1].style = doc.styles["Heading 1"]
    bullet(doc, [("Checking the 45 interesting pairs against the Prozorro record.", True),
                 (" The hand review is done. What remains is to take the 42 unrelated-name "
                  "pairs and the 10 public-private ones, which overlap heavily, and look at "
                  "the specific lots they met on: who won, at what margin, and whether the "
                  "pattern looks like rotation or cover bidding. That is a reviewable list of "
                  "about 45 cases rather than a statistic.", False)])
    bullet(doc, [("Confirming the Prozorro single-bid rule", True),
                 (" from the documentation, which unlocks Q1 and finishes Q4.", False)])
    bullet(doc, [("Checking whether the harvested tender text is usable", True),
                 (", which decides whether Q9 is ready to start.", False)])
    bullet(doc, [("Two questions for Anna.", True),
                 (" First, 424 rows of court outcomes to label, which is a 30-row job once "
                  "sorted by where our two automatic classifiers disagree. Second, whether "
                  "shadow bidders in practice use fictitious companies or rings of real ones, "
                  "because the data now says the entities are real and that changes which "
                  "mechanism we should be modelling.", False)])

    doc.add_paragraph()
    para(doc,
         "Scripts and result files are on branch mark/audit under cartel-screening-audit/. "
         "Every figure here is reproducible.",
         size=9, color=GREY)

    OUT.parent.mkdir(parents=True, exist_ok=True)
    doc.save(OUT)
    plainify(OUT)   # black Times New Roman, no shading
    print(f"wrote {OUT}")


if __name__ == "__main__":
    build()
