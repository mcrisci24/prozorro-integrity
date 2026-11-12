# © 2026 Mark Crisci. All rights reserved. Proprietary and confidential; see LICENSE.
"""Short version of the results document, for reading rather than referencing.

The full write-up is sixteen sections because every figure carries its caveat and its
provenance. That is right for a document people will argue with, and wrong for one people
need to read before a meeting. This is the same results, condensed to the number that
matters in each case, with the caveats compressed into a single block at the end rather
than attached to every line. The recommendations come first, because after the
29 October meeting they are what Roman asked for.

Everything here is drawn from Mark_Crisci_Results_To_Date.docx. Nothing is new, nothing is
rounded differently, and no caveat is dropped, only moved.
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

OUT = DELIV / "Mark_Crisci_Results_Brief.docx"

INK = RGBColor(0x00, 0x00, 0x00)
GREY = RGBColor(0x00, 0x00, 0x00)
GREEN = RGBColor(0x00, 0x00, 0x00)
AMBER = RGBColor(0x00, 0x00, 0x00)


def shade(cell, hexcolor):
    return  # plain documents: no cell shading
    el = OxmlElement("w:shd")
    el.set(qn("w:val"), "clear")
    el.set(qn("w:fill"), hexcolor)
    cell._tc.get_or_add_tcPr().append(el)


def setup(doc):
    s = doc.sections[0]
    s.page_width, s.page_height = Inches(8.5), Inches(11)
    s.left_margin = s.right_margin = Inches(0.8)
    s.top_margin = s.bottom_margin = Inches(0.7)
    n = doc.styles["Normal"]
    n.font.name = "Times New Roman"
    n.font.size = Pt(10)
    n.font.color.rgb = INK
    n.paragraph_format.space_after = Pt(6)
    n.paragraph_format.line_spacing = 1.08
    for name, size in (("Heading 1", 13), ("Heading 2", 11)):
        st = doc.styles[name]
        st.font.name = "Times New Roman"
        st.font.size = Pt(size)
        st.font.bold = True
        st.font.color.rgb = INK
        st.paragraph_format.space_before = Pt(13)
        st.paragraph_format.space_after = Pt(4)
        st.paragraph_format.keep_with_next = True


def para(doc, text="", bold=False, italic=False, size=None, color=None, after=None):
    p = doc.add_paragraph()
    if text:
        r = p.add_run(text)
        r.bold, r.italic = bold, italic
        if size:
            r.font.size = Pt(size)
        if color:
            r.font.color.rgb = color
    if after is not None:
        p.paragraph_format.space_after = Pt(after)
    return p


def h1(doc, t):
    p = doc.add_paragraph(style="Heading 1")
    p.add_run(t)


def h2(doc, t):
    p = doc.add_paragraph(style="Heading 2")
    p.add_run(t)


def rich(doc, parts, after=None):
    p = doc.add_paragraph()
    for t, b in parts:
        p.add_run(t).bold = b
    if after is not None:
        p.paragraph_format.space_after = Pt(after)
    return p


def bullet(doc, parts):
    if isinstance(parts, str):
        parts = [(parts, False)]
    p = doc.add_paragraph(style="List Bullet")
    for t, b in parts:
        p.add_run(t).bold = b
    p.paragraph_format.space_after = Pt(3)
    p.paragraph_format.left_indent = Inches(0.26)
    return p


def table(doc, headers, rows, widths, fs=8.5):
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
        pr.paragraph_format.space_before = pr.paragraph_format.space_after = Pt(1)
        r = pr.add_run(h)
        r.bold = True
        r.font.size = Pt(fs)
    for row in rows:
        cells = t.add_row().cells
        for i, v in enumerate(row):
            cells[i].width = Inches(widths[i])
            pr = cells[i].paragraphs[0]
            pr.paragraph_format.space_before = pr.paragraph_format.space_after = Pt(1)
            txt = str(v)
            r = pr.add_run(txt.lstrip("*"))
            r.bold = txt.startswith("*")
            r.font.size = Pt(fs)
    doc.add_paragraph().paragraph_format.space_after = Pt(2)
    return t


def callout(doc, label, text, color):
    p = doc.add_paragraph()
    r = p.add_run(label + "  ")
    r.bold = True
    r.font.color.rgb = color
    r.font.size = Pt(9.5)
    p.add_run(text).font.size = Pt(9.5)
    p.paragraph_format.left_indent = Inches(0.15)
    p.paragraph_format.space_after = Pt(7)
    return p


def build():
    doc = Document()
    setup(doc)

    para(doc, "Where the work stands, in brief", size=17, bold=True, after=1)
    para(doc, "Prozorro procurement corruption  |  Mark Crisci  |  5 November 2026",
         size=9, color=GREY, after=3)
    para(doc, "The full version with every caveat and provenance is "
              "Mark_Crisci_Results_To_Date.docx.", size=9, italic=True, color=GREY, after=10)

    # ------------------------------------------------------------ the pivot
    h1(doc, "Where we are after the meeting with Roman")
    para(doc,
         "We cannot name corrupt companies or officials from public data. Individuals are "
         "redacted in court decisions, the corruption register has no company code, and "
         "Ukraine has issued zero criminal convictions for bid rigging in fourteen years. "
         "What the data does show is a set of clear patterns about where the system fails "
         "and where it works. As Roman suggested, we have turned those patterns into "
         "working mechanisms. None of them depends on proving that any individual is "
         "corrupt, and none of them is a \"corruption score\": each output is a reason to "
         "look more closely, and the decision stays with the buyer, auditor, regulator or "
         "court.")

    # ---------------------------------------------------------- the patterns
    h1(doc, "The patterns")
    table(doc,
          ["", "Pattern", "Evidence"],
          [["N1", "*Competition is faked with sister companies",
            "Competing firms share an owner 24x more often than the same firms paired with "
            "others. Then they are the only two bidders on 60% of their lots (15% for "
            "others), and AMCU has found both guilty 1 time in 10 (1 in 83 for others)."],
           ["N2", "*Enforcement follows complaints and size, not collusion",
            "Firm size alone predicts AMCU sanctions as well as all behaviour together. In a "
            "staged two-bidder lot the loser is the sister company, so nobody complains."],
           ["N3", "*The labels oversight depends on are disappearing",
            "DASU stopped coding findings in late 2024 (81.1% to 3.4% to zero). The 2018 "
            "dictionary has no code for 6 of the 14 kinds of violation found today."],
           ["N4", "*The registers do not connect",
            "No company code in the corruption register. AMCU publishes only three years, "
            "without fines. No trace of DASU findings feeding AMCU (0.93x, p = 0.28)."],
           ["N5", "*Bid rigging never reaches a criminal court",
            "0 convictions in 17,746 cases. Procurement convictions for related crimes hit "
            "buyer-side officials, not colluding suppliers."],
           ["P1", "*When AMCU decides, the decision holds", "91.3% upheld on appeal."],
           ["P2", "*The information needed is already public",
            "98.82% of firms are real and registered; 146 of the 188 pairs have openly "
            "related names. Nobody is checking."],
           ["P3", "*No wave of new shells, and cheap methods work",
            "Owners register fewer firms after a sanction (0.88x). A word-count model "
            "matches an LLM; logistic regression matches neural networks."]],
          [0.35, 2.3, 4.25])

    # --------------------------------------------------- the recommendations
    h1(doc, "Seven recommendations")
    for title, body in [
        ("1. Review automatically when two bidders on the same lot share an owner.  ",
         "When bids open, check every pair of bidders against the state register for a "
         "shared founder, director or beneficial owner (full three-part name, ignoring names "
         "on more than ten firms nationally). Show it to the evaluation committee and log "
         "it for DASU and AMCU; the match triggers a review without waiting for a complaint. "
         "For buyers, DASU and Dozorro monitors. Answers N1 and P2. "
         "Built offline: the join, the 188 pairs, the Snowflake views and two interactive "
         "pages. Needs a live register feed and the Prozorro API. An alert, not a ban: "
         "related firms may lawfully both bid, and careful actors use nominees, so it "
         "catches a floor."),
        ("2. Check every bidder automatically against AMCU's full history.  ",
         "Article 17 already requires refusing a bidder with an AMCU bid-rigging finding in "
         "the last three years, but the buyer must find it alone. A lookup inside Prozorro "
         "would return every AMCU decision for an EDRPOU and the date its exclusion ends. "
         "Answers N4 and P3. Data built: the rebuilt register, 2018 to 2026, 4,859 firms "
         "with exclusion end dates, loaded to Snowflake. 221 sanctioned firms won 1,700 "
         "lots within three years of their own decision, a floor and a list to check. The check must "
         "also cover founders, directors and contacts: 14.2% of sanctioned firms reappear under a linked "
         "new code, 2.4x the rate of other firms that stop bidding. AMCU should publish the "
         "full history with EDRPOU, fines and decision texts."),
        ("3. Give AMCU a proactive screen for the quiet markets.  ",
         "A monthly list per regional office of markets where the staged shape repeats: two "
         "bidders, one always wins, a shared owner, ranked within size bands. Not a model "
         "trained on past AMCU cases, which would repeat the bias. Test it by investigating "
         "listed cases and random cases side by side. Start in Zhytomyr region, 4.3x its "
         "normal share of staged lots. Answers N2 and P1. Partly built."),
        ("4. Restore DASU's violation codes and update the dictionary.  ",
         "An assistant suggests codes while the auditor writes, and the auditor confirms. "
         "Back-fill the 10,736 uncoded conclusions. Add codes for the seven categories the "
         "2018 dictionary lacks, including Ukraine Facility conditions (546 findings now "
         "invisible to the EU). Answers N3 and P3. Built: 0.836 micro F1 on unseen later "
         "documents, 87.1% of uncoded conclusions recovered. The dashboard now codes the whole "
         "backlog, or any uploaded file, in one step."),
        ("5. Connect the registers.  ",
         "Company codes, never private persons: NAZK records the employing body's EDRPOU; "
         "AMCU decisions carry tender numbers and firm EDRPOUs; the court register puts "
         "company codes and tender numbers in structured fields; and referrals from DASU to "
         "AMCU and from AMCU to NABU are recorded with outcomes. Answers N4 and N5. A policy "
         "change; we did these joins by hand to show they are possible."),
        ("6. Give DASU a favouritism indicator.  ",
         "Flag a supplier that wins at least twice as often at one buyer as it does "
         "elsewhere, adjusted for crowding. 371 relationships at 291 buyers. When DASU "
         "audits such a tender it finds a violation in choosing the winner 1.45x as often "
         "(54.6% vs 37.6%). Now also per named officer: 161 favoured officer-supplier pairs, "
         "DASU 54.5% vs 41.7%, and suppliers follow a moving officer (17.7% vs 12.5%). Built."),
        ("7. Make subcontracting visible; give small firms a safe report route.  ",
         "Only 1.4% of winning bids declare a subcontractor and post-award subcontracts "
         "are not recorded, so the middleman pattern is invisible. Require named "
         "subcontractors with EDRPOU, or the personal tax number for a sole trader (a "
         "quarter of all bids), record actual subcontracts after award, flag a winner "
         "paying a firm it beat or shares a phone, email or owner with, and add a \"middleman\" report type to NAZK's "
         "anonymous whistleblower portal and AMCU's leniency channel. Policy change."),
    ]:
        rich(doc, [(title, True), (body, False)], after=6)
    callout(doc, "Most ready to show:",
            "1, 2, 4 and 6, now run together on any single tender by the Tender X-ray: eight checks, "
            "each with its validation number. Questions for Roman: should bidders have to declare common "
            "ownership, is there a Ukrainian equivalent of EU Directive 2014/24 Article "
            "57(4)(d), and is there a referral duty between DASU, AMCU and NABU?", GREEN)

    # ------------------------------------------------------------- results
    h1(doc, "The evidence, in short")
    table(doc,
          ["", "Finding", "The number"],
          [["1", "*Firms that repeatedly bid on the same lots share owners far more often "
                 "than the same firms paired with others. AMCU has already found both "
                 "firms guilty in a tenth of the strongest pairs.",
            "*24x, p = 1.5e-91. Both firms sanctioned in 19 of 188 pairs, 10.1%, against "
            "1.2% of all recurring pairs: 8.4x, p = 3e-12. Either firm only 1.2x, which is "
            "the point. Survives the common-name test (8.8x on the rarest names)."],
           ["2", "*Commonly-owned pairs are usually the only two bidders on the lot.",
            "*60% of their shared lots against 15.4%, p = 7e-18. One firm takes every lot "
            "in 56.4% of pairs against 35.9%."],
           ["3", "A method that recovers the violation codes DASU stopped recording in "
                 "late 2024.",
            "0.836 micro F1 on a temporal holdout. 87.1% of the 10,736 uncoded conclusions "
            "now carry a code. An LLM was not better (0.857 vs 0.878)."],
           ["4", "Fourteen named categories of post-2024 violation. Six have no code in the "
                 "2018 dictionary; 546 findings concern the EU's Ukraine Facility.",
            "10.7% of the corpus uncovered on the reproducible test, 43.0% on the "
            "judgement test."],
           ["5", "What auditors find has shifted, not just how they record it.",
            "Four codes move more than 5 points after correction. Rank correlation "
            "+0.636."],
           ["6", "*Zero criminal convictions for bid rigging.",
            "*110.9 million court documents, 17,746 procurement cases, 0 convictions. 91.3% "
            "of appealed AMCU decisions upheld."],
           ["7", "Procurement convictions for related crimes do not reach our pairs.",
            "43,477 verdicts read, 1,157 procurement convictions, 2,004 firms named. 4 of "
            "the 367 firms in the 188 pairs, 1.09%, against 0.95% of all co-bidders."],
           ["8", "The corruption register is mostly paperwork.",
            "61,395 records: 44% late asset declarations, 30% criminal, 0.06% procurement."],
           ["9", "A forecasting model of AMCU sanctions mostly predicts firm size.",
            "Five size features AUC 0.758; best of seven learners on 27 features 0.762."],
           ["10", "*Where the pairs bid, and who favours whom (5 November).",
            "*Zhytomyr region 4.3x its share of staged lots; pairs bid together on 1,697 "
            "lots in 2020-22, 30 since. Most buyers spread their business (top supplier "
            "11.5% at the median; 81 of 10,096 give it half), and concentration mostly "
            "tracks small markets. Favoured relationships line up with DASU (1.45x), "
            "not AMCU. Price decides most awards, but the cheapest newcomer loses 31%."],
           ["11", "*Shared phone or email, sole traders included (6 November).",
            "*Company pairs on 3+ lots that file the same phone or email: both found guilty "
            "by AMCU 20.4% vs 1.1% (p = 3e-28); mostly not the 188 ownership pairs. Holds "
            "for sole traders (13.3% and 9.5% vs under 1%)."],
           ["12", "*Sanctions, war industries, triage, company flag (10 November).",
            "*Sanctioned firms win less (odds 0.76) and 71% stop bidding, but in defence they still "
            "win 2.6x the normal rate. 14.2% come back under a linked new code (2.4x other exiting firms), "
            "winning back a fifth of the lost business. Linked bidders cluster in army clothing and food. "
            "A tie, not the shape of a pair, is the signal: 8.6x. Company flag tested forward: 2.6x."],
           ["13", "*Every check on one tender: the Tender X-ray (11-12 November).",
            "*One tender id runs eight checks (cheapest bid lost, linked bidders, AMCU history, successor "
            "firm, buyer's and officer's favoured supplier, review priority, DASU result), each shown with "
            "its own validation number. A queue lists lots where the cheapest bid lost: 99% of DASU's "
            "unlawful-rejection findings had that sign (2.0x). The winner model did no better than this "
            "plain rule, so the rule is used."]],
          [0.22, 3.2, 3.48])

    h1(doc, "Negative results, each closing a line of enquiry")
    for t, d in [
        ("Companies do not register shortly before winning.",
         " Not usable as a flag at any threshold."),
        ("The shadow companies are real.", " 98.82% are in the state register."),
        ("Sanctioned owners do not reincorporate at a higher rate.",
         " 0.88x within the same person, p = 0.044."),
        ("A bigger model does not help.",
         " Neural networks and boosting land within 0.01 AUC of logistic regression."),
        ("A model of who should win does not find bad awards.",
         " As a 'surprise award' flag it scores AUC 0.467 against DASU findings; the plain rule "
         "'the cheapest bid lost' does as well."),
        ("Synchronised bid timing is not a collusion signal.",
         " The 38 always-synchronised pairs include no pair with both firms sanctioned."),
        ("Criminal convictions do not mark our pairs, and the corruption register cannot "
         "be joined to companies.", " 1.09% vs 0.95%; name matching 1.57x over chance."),
    ]:
        bullet(doc, [(t, True), (d, False)])

    h1(doc, "Claims withdrawn, nine of them mine")
    para(doc,
         "287 unexplained firms, 34 annulled decisions, a 3.06x ownership enrichment, 743 "
         "duplicate register rows, 745 new in-window rows, 6,723 synchronised pairs (really "
         "38), 98% top-100 precision (one firm counted 94 times), AMCU data in Snowflake "
         "(the GOLD flag is empty), and DASU findings feeding AMCU (not supported). A "
         "results document with no retractions in it is one nobody should trust.", after=4)

    h1(doc, "One thing the whole team needs to know")
    callout(doc, "Before writing another warehouse query:",
            "BRONZE_RAW_TENDERS stores 48.3% of its rows as VARCHAR JSON, and a path "
            "expression against a VARCHAR returns NULL with no error. Every query needs a "
            "type guard. Twelve GOLD signals are NULL in every row. The three-way join is "
            "now in PROZORRO.DEV and reproduces 188 / 19 / 1.21% exactly.", AMBER)

    h1(doc, "The caveats, in one place")
    para(doc,
         "An AMCU decision is a regulator's competition-law finding, not a criminal "
         "conviction, and nothing here should be written as one. The 188 pairs are 0.12% "
         "of 150,994 recurring pairs: a high-purity shortlist, not a map of the market, and "
         "78% of them have names that openly share a word. A shared owner is a register "
         "entry, not an allegation, and lists of firms are for investigators to check, not "
         "for publication. The criminal link is always to a company; individuals stay "
         "redacted. The pre-war against wartime comparison is not done yet. Defense cohorts "
         "are a selected sample because Ukraine redacts some wartime contracting, so every "
         "defense result is conditional.",
         size=9, color=GREY)

    para(doc, "")
    para(doc,
         "Scripts, result files and the full write-ups C1 to C15 are in the "
         "prozorro-research-master repository under cartel-screening-audit/. Every figure "
         "is reproducible.",
         size=8.5, color=GREY)

    OUT.parent.mkdir(parents=True, exist_ok=True)
    doc.save(OUT)
    plainify(OUT)   # black Times New Roman, no shading
    print(f"wrote {OUT}")


if __name__ == "__main__":
    build()
