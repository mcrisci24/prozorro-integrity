# © 2026 Mark Crisci. All rights reserved. Proprietary and confidential; see LICENSE.
"""Elevator pitch and idea pitch for Integrity Console, for investors and prospective clients.

Companion to the video walkthrough script (a Claude Doc, "Integrity Console: Video Walkthrough
Script"). Every product figure here was checked on 17 November 2026 against the live build or the
validated research; market figures cite the pages opened that day (listed under Sources). The money
estimate ("What it is worth") is C22, checked 19 November 2026; dollars at the NBU rate of that day.
American spelling throughout. Bracketed items are for Mark to fill in.

    py -3.12 analysis/run.py build_pitch_docx
"""
from __future__ import annotations

import sys as _sys
from pathlib import Path as _Path

_sys.path.insert(0, str(_Path(__file__).resolve().parents[1]))
from lib.paths import DELIV  # noqa: E402
from lib.plain_docx import plainify  # noqa: E402

from docx import Document  # noqa: E402
from docx.shared import Inches, Pt  # noqa: E402

OUT = DELIV / "Integrity_Console_Elevator_and_Idea_Pitch.docx"
USD_RATE = "₴45.20"   # NBU official rate, 19 November 2026 (bank.gov.ua NBUStatService)


def setup(doc):
    s = doc.sections[0]
    s.page_width, s.page_height = Inches(8.5), Inches(11)
    s.left_margin = s.right_margin = Inches(0.9)
    s.top_margin = s.bottom_margin = Inches(0.8)
    n = doc.styles["Normal"]
    n.font.name = "Times New Roman"
    n.font.size = Pt(11)
    n.paragraph_format.space_after = Pt(5)
    n.paragraph_format.line_spacing = 1.08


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


def heading(doc, text, size=13):
    # a bold line rather than a Word heading style, so nothing picks up theme colors
    p = para(doc, text, size=size, bold=True, after=3, before=10)
    p.paragraph_format.keep_with_next = True


def sub(doc, text):
    p = para(doc, text, size=11.5, bold=True, after=2, before=6)
    p.paragraph_format.keep_with_next = True


def quote(doc, text):
    # a passage meant to be said out loud: indented, plain
    p = para(doc, text, after=6)
    p.paragraph_format.left_indent = Inches(0.35)
    p.paragraph_format.right_indent = Inches(0.35)
    return p


def bullet(doc, lead, text=""):
    p = doc.add_paragraph(style="List Bullet")
    if lead:
        p.add_run(lead).bold = True
    p.add_run(text)
    p.paragraph_format.space_after = Pt(2)
    return p


def table(doc, header, rows, widths):
    t = doc.add_table(rows=1, cols=len(header))
    t.style = "Table Grid"
    for i, h in enumerate(header):
        c = t.rows[0].cells[i]
        c.text = ""
        c.paragraphs[0].add_run(h).bold = True
    for r in rows:
        cells = t.add_row().cells
        for i, v in enumerate(r):
            cells[i].text = v
    for row in t.rows:
        for i, w in enumerate(widths):
            row.cells[i].width = Inches(w)
            for p in row.cells[i].paragraphs:
                p.paragraph_format.space_after = Pt(1)
                for run in p.runs:
                    run.font.size = Pt(10)
    doc.add_paragraph().paragraph_format.space_after = Pt(2)
    return t


def keep_together(t):
    """No row splits across a page, and the table moves to the next page whole rather than in pieces."""
    from docx.oxml import OxmlElement
    for i, row in enumerate(t.rows):
        row._tr.get_or_add_trPr().append(OxmlElement("w:cantSplit"))
        if i < len(t.rows) - 1:
            for c in row.cells:
                for p in c.paragraphs:
                    p.paragraph_format.keep_with_next = True


def build():
    doc = Document()
    setup(doc)

    para(doc, "Integrity Console", size=20, bold=True, after=0)
    para(doc, "Elevator pitch and idea pitch", size=14, after=2)
    para(doc, "Mark Crisci  |  24 November 2026  |  Draft for investor and client conversations", size=9.5,
         italic=True, after=10)

    para(doc, "Integrity Console turns Ukraine's open procurement data into a short list of tenders worth a "
              "closer look, with the evidence attached. It is built, it runs on real data, and every signal "
              "is tested against independent enforcement records.")

    # ------------------------------------------------------------------ elevator pitch
    heading(doc, "1. Elevator pitch")
    sub(doc, "30 seconds (about 95 words)")
    quote(doc, "Ukraine needs an estimated 524 billion dollars to rebuild over the next decade, and much of that "
               "money will move through public tenders. The data is open, but nobody can read millions of bids. "
               "Integrity Console joins Ukraine's procurement records with the business register, "
               "competition-authority decisions and state-audit findings, and turns them into a short list of "
               "tenders worth a closer look, each with its evidence. One check alone, a rejected cheapest bid, marks "
               "tenders where the state auditor finds an unlawful rejection in one audit in sixteen, against one in "
               "1,500 of the rest. It is built, it runs on real data, and every signal is tested against later "
               "enforcement records, including the ones that failed.")
    sub(doc, "60 seconds (adds the proof and the ask)")
    quote(doc, "Ukraine needs an estimated 524 billion dollars to rebuild over the next decade, and much of it will "
               "move through public tenders. The data is open, but reading it is the bottleneck: auditors and "
               "investigators have to choose where to look, and the evidence sits in registers that do not talk to "
               "each other. Integrity Console joins them. One example of what it finds: companies that shared a phone "
               "or email with a rival before 2023 were sanctioned by the competition authority from 2023 on three "
               "times as often as the rest. Our Tender X-ray runs eight checks like that on any tender in seconds "
               "and shows how well each one held up on later, independent records. We serve the organizations that fund, audit or investigate Ukrainian public spending. We are "
               "[raising AMOUNT to reach MILESTONE / looking for pilot partners].")
    sub(doc, "One line for each listener")
    bullet(doc, "Lender or donor: ", "see which of the tenders you fund deserve a second look, before the money is spent.")
    bullet(doc, "State auditor or regulator: ", "spend scarce inspection time where the evidence points: one in sixteen "
                                               "audited tenders where the cheapest bid lost had an unlawful "
                                               "rejection, against about one in 1,500 of the rest.")
    bullet(doc, "Investigator or newsroom: ", "go from a tender ID to the owners, contacts and enforcement history "
                                             "behind it in seconds.")
    bullet(doc, "Investor: ", "an intelligence layer for a 524-billion-dollar recovery, with the validation already done.")

    # ------------------------------------------------------------------ idea pitch
    heading(doc, "2. Idea pitch (about three minutes)")

    sub(doc, "The problem")
    para(doc, "Ukraine's recovery needs an estimated $524 billion over ten years (RDNA4, February 2025), and the EU "
              "alone has earmarked up to €50 billion for 2024 to 2027 through the Ukraine Facility, with an audit "
              "board set up to watch how it is used. Procurement data is published in the open through Prozorro, "
              "but oversight capacity has not kept pace. The competition authority issued 199 decisions in 2022, "
              "against 662 in 2021. At the end of 2024 the state auditor's conclusions stopped carrying violation "
              "codes: the coded share fell from 81% to 3%, then to zero. The registers that hold the evidence (the "
              "business register, enforcement decisions, audit findings, court records) are not linked by code.")

    sub(doc, "The insight")
    para(doc, "In an open reverse auction, the price patterns that catch cartels elsewhere barely work: in our tests "
              "the classic bid-timing screen ranked no better than chance. What works is the tie between bidders: a "
              "shared owner, phone or email. Firms that meet often but have no tie are only weakly unusual (at most "
              "1.7 times the normal rate). Looking back, both firms were sanctioned in 20.4% of tied pairs, against "
              "1.1%. Looking forward, a shared contact before 2023 tripled the chance of a first sanction from 2023 "
              "(9.8% against 3.3%).")

    sub(doc, "The product")
    bullet(doc, "Tender X-ray: ", "eight checks on any tender on one page, each with how well it held up on "
                                 "independent data; save as a case, watch it, export the evidence.")
    bullet(doc, "Investigations: ", "every company, buyer and pair of bidders opens as its own case file.")
    bullet(doc, "Screens: ", "linked bidders, quiet markets, favoritism, subcontracting chains.")
    bullet(doc, "Enforcement tools: ", "an Article 17 check for the competition authority, a coding assistant for "
                                      "state-audit conclusions, a review-priority list.")
    bullet(doc, "Workspace: ", "cases, watchlists, alerts, team roles, an audit log and an API; Ukrainian and English.")
    para(doc, "Status: a working product on real data, running on a local build. It is not yet hosted for customers.",
         italic=True)

    sub(doc, "The proof")
    table(doc, ["Signal", "Tested against", "Result"], [
        ["Shared phone or email with a rival, bids before 2023", "First competition-authority sanction from 2023", "9.8% against 3.3% (3.0 times; 2.4 to 3.6 with co-defendants counted once)"],
        ["Contact officer's favored supplier, flagged from earlier years only", "State-audit findings the next year", "Winner should have been rejected in 50% of 28 audits, against 25%: too few to rely on"],
        ["Cheapest bid lost", "State-audit findings of unlawful rejection, 2020-24", "6.4% of concluded audits with the sign (295 of 4,604), against 0.07% without (3 of 4,518)"],
        ["Successor firm after a sanction", "Business register", "Sanctioned firms reopen under a new code 19.3% of the time, against 8.2%"],
        ["Review priority, 2+ ties", "Later sanctions", "13.2% later sanctioned, against 3.4% (optimistic: chosen after a first version failed; owner data are a 2026 snapshot)"],
        ["Buyer's favored supplier, flagged from earlier years only", "State-audit findings the next year", "No reliable difference out of time; not used as evidence"],
        ["Coding assistant", "The auditor's own codes", "Micro F1 0.836 on later documents; restores a code to 87% of 10,736 uncoded conclusions"],
    ], [1.9, 1.8, 3.0])
    para(doc, "The product reproduces the original research console's numbers exactly, and checks that "
              "automatically: 73 back-end tests and 55 browser tests passed on 17 November 2026.")

    sub(doc, "What it is worth, in money")
    para(doc, "One of the eight checks can be measured in money: the cheapest bid losing. When a buyer rejects "
              "the cheapest bid without legal grounds, it pays the difference to a dearer bidder, and Ukraine's "
              "state auditor records that finding. Four different amounts, which must not be confused:"
         ).paragraph_format.keep_with_next = True
    worth = table(doc, ["", "Hryvnias", "Dollars", "What it means"], [
        ["Price gap in never-audited tenders where the cheapest bid lost, a year (2023-25)",
         "₴4.7 billion", "$104 million", "Measured. Mostly lawful: a cheaper bid is often rightly rejected."],
        ["Share of that gap the auditor confirmed as unlawful, where it audited (2020-24)",
         "10.8%", "", "Measured. 95% interval 3.1% to 20.8%; audited tenders are not a random sample."],
        ["Scenario: gap in never-audited tenders like the confirmed ones, a year",
         "₴97 to 510 million", "$2.1 to 11.3 million",
         "A scenario, not an estimate: the audited rate cut by up to three quarters for selection."],
        ["Money actually recovered", "not measured", "",
         "The auditor records whether a violation was remedied, not amounts returned."],
        ["A typical confirmed case", "₴105,000", "$2,300", "The middle of 295 cases the auditor confirmed."],
        ["The largest confirmed case", "₴159 million", "$3.5 million",
         "A 2024 road-maintenance contract in Chernivtsi oblast: the three cheapest bids were rejected."],
        ["For scale: every such tender in a year", "₴297 billion awarded", "$6.6 billion",
         "The difference to the cheapest bid is ₴7.7 billion ($171 million), most of it lawful."],
    ], [1.9, 1.15, 1.05, 2.6])
    keep_together(worth)
    para(doc, "For an auditor the same check changes the odds: one in sixteen audited tenders where the cheapest "
              "bid lost had an unlawful rejection, against about one in 1,500 of the rest. Moving 1,000 of the "
              "auditor's roughly 10,600 audits a year onto flagged tenders would find about 60 more, if the rate "
              "held for the added tenders.")
    para(doc, f"Dollars at the National Bank of Ukraine rate for 19 November 2026, {USD_RATE} per dollar. These are "
              "findings by the state auditor, not convictions, and price gaps, not proven overpayment. The scenario "
              "is wide because the auditor mostly audits tenders it already suspects; a pilot that audits a random "
              "sample of about 300 flagged tenders would measure the rate directly. Corrected on 24 November 2026: "
              "an earlier version overstated this amount about twofold (see the correction history).",
         size=10, italic=True)

    sub(doc, "Who pays")
    table(doc, ["Customer", "The job", "What they use"], [
        ["International lenders and donors", "Oversight of the projects they fund", "Watchlists, Tender X-ray, evidence reports"],
        ["Ukrainian oversight bodies", "Aim limited inspection capacity", "Review priority, Article 17 check, coding assistant, referral log"],
        ["Banks and insurers vetting contractors", "Due diligence on a supplier", "Company case files, API"],
        ["Newsrooms and monitoring groups", "Find and document stories", "Tender X-ray, pair pages, exports"],
    ], [2.0, 2.0, 2.7])
    para(doc, "Government bodies may be easier to reach through donor-funded deployments than through direct sales "
              "[to validate in pilot conversations]. No organization is a customer or partner yet.")

    sub(doc, "Business model")
    para(doc, "Subscriptions per organization. Three tiers are already built and their limits are enforced by the "
              "product; prices are not set and billing is not connected.")
    table(doc, ["Plan", "Investigations a day", "Watched items", "Seats", "Exports", "API", "Names of private persons"], [
        ["Free", "25", "10", "1", "No", "No", "No (pseudonyms)"],
        ["Professional", "500", "500", "5", "Yes", "Yes", "Yes"],
        ["Enterprise", "100,000", "100,000", "500", "Yes", "Yes", "Yes"],
    ], [1.0, 1.0, 0.9, 0.6, 0.7, 0.5, 1.6])
    para(doc, "Prices: [TO SET]. A data API for customers who want the signals inside their own systems.")

    sub(doc, "Why now")
    bullet(doc, "The money is moving: ", "a $524 billion need and up to €50 billion of EU support for 2024 to 2027.")
    bullet(doc, "The oversight gap is measurable: ", "fewer competition-authority decisions since the invasion, and no "
                                                    "violation codes on audit conclusions since the end of 2024.")
    bullet(doc, "The work is done: ", "the signals are validated and the product is built.")

    sub(doc, "Why us")
    bullet(doc, "", "A research program over Ukraine's Prozorro data since 2015, with every signal tested against "
                    "independent enforcement records, including the results that did not work.")
    bullet(doc, "", "A product that reproduces that research exactly, in Ukrainian and English.")
    bullet(doc, "", "[Founder background: Mark Crisci. TO WRITE]")

    sub(doc, "Risks we name before you ask")
    bullet(doc, "Data licensing: ", "we have not found a published license for Prozorro's data; Ukraine's open-data "
                                   "rules generally allow reuse with attribution. To confirm in writing before selling.")
    bullet(doc, "Personal data: ", "names of officers and founders are shown only to plans and roles allowed to see "
                                  "them; a legal review under Ukraine's personal-data law comes before launch.")
    bullet(doc, "Data freshness: ", "a nightly refresh from Prozorro's public feed has run since 24 November 2026 "
                                   "and is loading the backlog from April. The competition-authority and "
                                   "company-register refreshes are scheduled too, but are blocked for now: the "
                                   "government portal they come from is refusing downloads.")
    bullet(doc, "Coverage: ", "classified defense purchases are not published, so defense results cover only what is.")
    bullet(doc, "Labels: ", "enforcement records are selective. A flag is a reason to look closer, not proof; "
                           "unaudited is not clean; some flags will be wrong.")

    sub(doc, "Next 90 days, and the ask")
    bullet(doc, "", "Host a pilot environment; the nightly data refresh is already built and running.")
    bullet(doc, "", "Settle data licensing and the personal-data review.")
    bullet(doc, "", "Finish the production basics: database migrations, email verification, password reset.")
    bullet(doc, "", "Run pilots with two or three organizations.")
    para(doc, "The ask: [AMOUNT] for [MONTHS] to reach [MILESTONE]. Contact: [NAME, EMAIL].", bold=True, before=4)

    # ------------------------------------------------------------------ sources
    heading(doc, "Sources", size=11.5)
    for s in [
        "UN Ukraine, \"Updated Ukraine Recovery and Reconstruction Needs Assessment released\", 25 February 2025: "
        "$524 billion over the next decade, as of 31 December 2024 (Government of Ukraine, World Bank Group, "
        "European Commission, United Nations). "
        "https://ukraine.un.org/en/289807-updated-ukraine-recovery-and-reconstruction-needs-assessment-released",
        "LB.ua, \"EU Commission establishes audit board\", 17 June 2024: an audit board to monitor Ukraine's use of "
        "the €50 billion Ukraine Facility. https://en.lb.ua/news/2024/06/17/30022_eu_commission_establishes_audit.html",
        "Mind.ua, \"50bn euros from the EU\", 26 June 2023: up to €50 billion for 2024 to 2027. "
        "https://mind.ua/en/openmind/20259130-50bn-euros-from-the-eu-funding-rules-and-ukraines-obligations-regarding-received-aid",
        "Product and research figures: the live Integrity Console build, the validated research outputs "
        "(write-ups C1 to C19), and platform/docs/TEST_REPORT.md, checked 17 November 2026.",
        "Money estimate: write-up C22 (docs/cartel/C22_value_estimate.md), from the state auditor's monitoring "
        "records and every fully priced competitive lot, checked 19 November 2026; the three largest cases "
        "checked on the public Prozorro API. Exchange rate: National Bank of Ukraine, official rate for "
        "19 November 2026. https://bank.gov.ua/en/markets/exchangerates",
    ]:
        p = para(doc, s, size=9.5, after=3)
        p.paragraph_format.left_indent = Inches(0.2)

    doc.save(OUT)
    plainify(OUT)
    print(f"wrote {OUT}")


def main():
    build()


if __name__ == "__main__":
    main()
