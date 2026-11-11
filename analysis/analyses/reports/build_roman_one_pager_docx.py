# © 2026 Mark Crisci. All rights reserved. Proprietary and confidential; see LICENSE.
"""One-page summary of the findings and recommendations, written for Roman.

Roman is a lawyer, not a data person, and English is his second language. So this page
uses short sentences, everyday words and only the numbers that matter, each one said
the simple way ("1 pair in 10") instead of the statistical way ("10.11%, p = 2.8e-12").

Everything here comes from Mark_Crisci_Results_To_Date.docx. Nothing is new and nothing
is rounded differently. If a number changes there, change it here too.

    py -3.12 analysis/run.py build_roman_one_pager_docx
"""
from __future__ import annotations

import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parents[2]))
from lib.plain_docx import plainify  # noqa: E402
from lib.paths import DELIV  # noqa: E402

from docx import Document
from docx.shared import Inches, Pt

OUT = DELIV / "Roman_One_Page_Summary.docx"


def setup(doc):
    # 10pt with these margins keeps all nine findings and seven recommendations on one page
    s = doc.sections[0]
    s.page_width, s.page_height = Inches(8.5), Inches(11)
    s.left_margin = s.right_margin = Inches(0.7)
    s.top_margin = s.bottom_margin = Inches(0.55)
    n = doc.styles["Normal"]
    n.font.name = "Times New Roman"
    n.font.size = Pt(10)
    n.paragraph_format.space_after = Pt(3)
    n.paragraph_format.line_spacing = 1.04


def para(doc, text, size=None, bold=False, italic=False, after=None):
    p = doc.add_paragraph()
    r = p.add_run(text)
    r.bold, r.italic = bold, italic
    if size:
        r.font.size = Pt(size)
    if after is not None:
        p.paragraph_format.space_after = Pt(after)
    return p


def heading(doc, text):
    # a bold line rather than a Word heading style, so nothing picks up theme colours
    p = para(doc, text, size=11, bold=True, after=2)
    p.paragraph_format.space_before = Pt(6)
    p.paragraph_format.keep_with_next = True


def item(doc, lead, text, style="List Bullet"):
    # one finding or recommendation: a bold lead-in, then the plain explanation
    p = doc.add_paragraph(style=style)
    p.add_run(lead).bold = True
    p.add_run(text)
    p.paragraph_format.space_after = Pt(2)
    p.paragraph_format.left_indent = Inches(0.22)
    return p


def build():
    doc = Document()
    setup(doc)

    para(doc, "What we found in the Prozorro data", size=15, bold=True, after=0)
    para(doc, "A one-page summary for Roman  |  Mark Crisci  |  5 November 2026",
         size=9, after=4)

    heading(doc, "What we did")
    para(doc,
         "We joined three public sources for the first time: Prozorro (which companies "
         "bid against each other), the state company register (who owns each company) "
         "and AMCU decisions (which companies were found guilty of bid rigging). We also "
         "used computer methods to read 22,000 DASU audit reports and 43,477 criminal "
         "court verdicts.")

    heading(doc, "What we found")
    item(doc, "Fake competition. ",
         "Companies that often bid against each other share the same owner 24 times more "
         "often than they share an owner with other companies. After we remove common "
         "names, 188 pairs of companies remain.")
    item(doc, "AMCU confirms it. ",
         "In these 188 pairs, AMCU found both companies guilty in 1 pair out of 10. In "
         "other pairs it is 1 out of 83. When two bidders give the same phone number or "
         "email, it is 1 out of 5, and this also catches sole traders. AMCU never saw our "
         "method, so this is an independent confirmation.")
    item(doc, "How it works. ",
         "The two companies are often the only bidders (60% of their shared lots, against "
         "15% for other pairs), and in 56% of the pairs the same company always wins (36% "
         "for others). The second company seems to be there only to lose.")
    item(doc, "No criminal convictions for bid rigging. ",
         "In 14 years of court records (110.9 million documents, 17,746 procurement and "
         "competition cases) there is not one criminal conviction for bid rigging. AMCU "
         "handles it with fines, and courts confirm 91% of the AMCU decisions that "
         "companies appeal.")
    item(doc, "Criminal cases reach officials, not companies that rig bids. ",
         "Of 43,477 verdicts for fraud, embezzlement, abuse of office and bribery, 1,157 "
         "are procurement convictions. Most of the companies they name are buyers. Only "
         "4 of the 367 companies in our pairs appear, the same rate as for any bidder.")
    item(doc, "The corruption register is mostly paperwork. ",
         "44% of the 61,395 NAZK records are late asset declarations, and only 37 mention "
         "procurement. The register has no company codes, so it cannot be connected to "
         "companies.")
    item(doc, "DASU stopped labelling its findings. ",
         "At the end of 2024 the share of findings with a violation code fell from 81% "
         "to 3%, then to zero. Our computer model reads the text and adds a code back to "
         "87% of the 10,736 unlabelled reports. The official code list is from 2018. It "
         "has no code for 6 of the 14 types of violation found today, including 546 "
         "reports about the EU's Ukraine Facility.")
    item(doc, "AMCU mostly catches big companies. ",
         "A model that predicts who AMCU will punish next mostly finds big, active "
         "companies. They meet real competitors, and real competitors complain. In fake "
         "competition the losing bidder belongs to the same owner, so nobody complains.")
    item(doc, "Where and who. ",
         "The pairs bid together most in Zhytomyr region (4.3 times its normal share). "
         "Most buyers spread their contracts over many companies. When one company wins "
         "far more often from a buyer than it does elsewhere, DASU "
         "finds a wrong choice of winner 1.45 times as often. Punished companies mostly stop "
         "bidding, except in defence.")

    heading(doc, "What we recommend")
    para(doc, "Each tool gives a reason to look closer. None of them declares anyone guilty.",
         after=2)
    for lead, text in [
        ("Start a review automatically ", "when two bidders on the same lot share an "
                                          "owner, phone or email. (Mostly built.)"),
        ("Check every bidder automatically ", "against AMCU's full history, as Article 17 "
                                              "already requires. (Data built.)"),
        ("Give AMCU a regular list of quiet markets ", "that show signs of fake "
                                                       "competition, so its cases do not "
                                                       "depend only on complaints."),
        ("Give DASU a tool that suggests violation codes, ", "and update the 2018 code "
                                                              "list. (Built.)"),
        ("Connect the registers ", "with company codes, and record every case DASU sends "
                                   "to AMCU and every case AMCU sends to NABU."),
        ("Give DASU a warning ", "when one company wins far more often from a buyer than "
                                 "anywhere else. (Built.)"),
        ("Make subcontracting visible, ", "with a code for every subcontractor, including "
                                          "sole traders, and give small firms a safe way to "
                                          "report a middleman through NAZK's existing "
                                          "anonymous portal."),
    ]:
        item(doc, lead, text, style="List Number")

    heading(doc, "What we cannot say")
    para(doc,
         "Court records hide names, but the NAZK register names 288 of the 1,157 people "
         "convicted in procurement cases, and we can name the officers behind each flag. A "
         "shared owner is not proof of a crime, and an AMCU decision is a competition "
         "finding, not a criminal conviction. 188 pairs is a minimum: 146 of them have "
         "similar company names, and careful people would hide the link better. Some "
         "military purchases are secret during the war, so we cannot see them.")

    heading(doc, "Questions for you")
    para(doc,
         "Should bidders have to declare when they share an owner with another bidder on "
         "the same lot? Is there a legal duty for DASU, AMCU and NABU to send cases to "
         "each other?")

    para(doc,
         "All numbers come from public data and our own scripts. The full details are in "
         "Mark_Crisci_Results_To_Date.docx.", size=8.5, italic=True, after=0)

    OUT.parent.mkdir(parents=True, exist_ok=True)
    doc.save(OUT)
    plainify(OUT)   # black Times New Roman, no shading
    print(f"wrote {OUT}")


if __name__ == "__main__":
    build()
