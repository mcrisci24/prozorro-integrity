# © 2026 Mark Crisci. All rights reserved. Proprietary and confidential; see LICENSE.
"""Draft collaboration, credit and intellectual-property agreement between Mark Crisci and Matthew R. MacFarlane.

A draft for discussion, not legal advice. The facts in the background section were checked on
24 November 2026: the Snowflake load date, the 30 September authorship rule (PROJECT_STATE),
the cartelnet.org registration date (RDAP), NCF Regulation 1-1015 (Inventions and Works, revised
9 June 2018). Bracketed items are for the two parties to settle. Plain style, American spelling.

    py -3.12 analysis/run.py build_collaboration_agreement_docx
"""
from __future__ import annotations

import sys as _sys
from pathlib import Path as _Path

_sys.path.insert(0, str(_Path(__file__).resolve().parents[1]))
from lib.paths import DELIV  # noqa: E402
from lib.plain_docx import plainify  # noqa: E402

from docx import Document  # noqa: E402
from docx.shared import Inches, Pt  # noqa: E402

OUT = DELIV / "Collaboration_Agreement_Crisci_MacFarlane_DRAFT.docx"


def setup(doc):
    s = doc.sections[0]
    s.page_width, s.page_height = Inches(8.5), Inches(11)
    s.left_margin = s.right_margin = Inches(1.0)
    s.top_margin = s.bottom_margin = Inches(0.9)
    n = doc.styles["Normal"]
    n.font.name = "Times New Roman"
    n.font.size = Pt(11)
    n.paragraph_format.space_after = Pt(5)
    n.paragraph_format.line_spacing = 1.1


def para(doc, text, size=None, bold=False, italic=False, after=None, before=None, indent=None):
    p = doc.add_paragraph()
    r = p.add_run(text)
    r.bold, r.italic = bold, italic
    if size:
        r.font.size = Pt(size)
    if after is not None:
        p.paragraph_format.space_after = Pt(after)
    if before is not None:
        p.paragraph_format.space_before = Pt(before)
    if indent is not None:
        p.paragraph_format.left_indent = Inches(indent)
    return p


def heading(doc, text):
    p = para(doc, text, size=12, bold=True, after=3, before=10)
    p.paragraph_format.keep_with_next = True


def clause(doc, number, text):
    """A numbered clause: the number in bold, then the text, with a hanging indent."""
    p = doc.add_paragraph()
    p.add_run(f"{number}  ").bold = True
    p.add_run(text)
    p.paragraph_format.left_indent = Inches(0.45)
    p.paragraph_format.first_line_indent = Inches(-0.45)
    p.paragraph_format.space_after = Pt(4)
    return p


def bullet(doc, text):
    p = doc.add_paragraph(style="List Bullet")
    p.add_run(text)
    p.paragraph_format.space_after = Pt(2)
    return p


def build():
    doc = Document()
    setup(doc)

    para(doc, "Collaboration, Credit and Intellectual Property Agreement", size=17, bold=True, after=2)
    para(doc, "DRAFT FOR DISCUSSION  |  24 November 2026", size=10, after=2)
    para(doc, "This draft is not legal advice. Each party should have it reviewed, including by the "
              "intellectual-property office of any university that employs or enrolls them, before signing. "
              "Items in [brackets] are for the parties to settle.", size=10, italic=True, after=10)

    heading(doc, "Parties")
    clause(doc, "1.", "Mark Crisci (\"Crisci\").")
    clause(doc, "2.", "Matthew R. MacFarlane (\"MacFarlane\").")

    heading(doc, "Background")
    clause(doc, "A.", "MacFarlane set up the Snowflake account PROZORRO, loaded Prozorro procurement records into "
                      "it (PROZORRO.BRONZE.BRONZE_RAW_TENDERS, last loaded 23 April 2026), and wrote the "
                      "cartel-screening pipeline in his repository Prozorro-Research-Project "
                      "(papers/cartel-screening).")
    clause(doc, "B.", "At the project meeting of 30 September 2026 the team agreed that whoever takes a paper "
                      "becomes its primary author. Crisci took the paper \"Catching Cartels Before the Regulator "
                      "Does: Out-of-Time Screening for Bid Rigging in Ukraine's Public Procurement\" (the \"Paper\").")
    clause(doc, "C.", "Since then Crisci has audited the Paper, rebuilt the competition-authority register and the "
                      "company-register ownership data, written further studies, built a research console and the "
                      "Integrity Console platform, and set up a scheduled data refresh. This work is held in his "
                      "own private repository under a proprietary notice. In the PROZORRO account it writes only "
                      "to objects in the DEV schema whose names begin with MC_.")
    clause(doc, "D.", "The website cartelnet.org, registered on 20 November 2026, describes a graduate deep-learning "
                      "capstone built on the Paper's design and pipeline. It names no authors. [If MacFarlane did "
                      "not build or contribute to cartelnet.org, delete this recital and section 5.]")
    clause(doc, "E.", "The parties want to settle credit, ownership, infrastructure and any commercial use before "
                      "working further together.")

    heading(doc, "1. Definitions")
    clause(doc, "1.1", "\"Background IP\" means anything a party created before this agreement or outside it: code, "
                       "data, documents, models, designs and know-how.")
    clause(doc, "1.2", "\"Crisci Background IP\" and \"MacFarlane Background IP\" are listed in Schedules A and B.")
    clause(doc, "1.3", "\"Joint Results\" means work the parties create together under this agreement after it is "
                       "signed.")
    clause(doc, "1.4", "\"Integrity Console\" means Crisci's software platform and research console, listed in "
                       "Schedule A.")
    clause(doc, "1.5", "\"CartelNet\" means the models, data products and website at cartelnet.org, to the extent "
                       "MacFarlane created them.")

    heading(doc, "2. What each party keeps")
    clause(doc, "2.1", "Each party keeps all rights in its own Background IP. Nothing in this agreement transfers or "
                       "licenses Background IP unless a later section says so in writing.")
    clause(doc, "2.2", "Access to a repository, a warehouse, a meeting, a demonstration or an output does not grant "
                       "any right to use, copy or present it.")
    clause(doc, "2.3", "Neither party will copy, commit to or push to the other's repositories without the other's "
                       "written permission.")

    heading(doc, "3. The Paper")
    clause(doc, "3.1", "Crisci is first author. MacFarlane is [second author]. Any other authors are [to be agreed by "
                       "the team].")
    clause(doc, "3.2", "The Paper will carry a contributions statement using the CRediT roles, agreed by all authors. "
                       "[Proposed: MacFarlane: data curation, software, methodology for the pipeline and models; "
                       "Crisci: validation, formal analysis, investigation, writing. To be completed jointly.]")
    clause(doc, "3.3", "No submission, preprint or public posting of the Paper without the written approval of every "
                       "author of the final text.")
    clause(doc, "3.4", "The Paper and any work derived from it will: (a) state data dates exactly (Prozorro bids to "
                       "17 April 2026; competition-authority decisions to 21 September 2026); (b) not describe the "
                       "design as pre-registered, or any test as locked, unless a dated record made before the "
                       "outcomes were seen can be shown; (c) describe model scores as reasons to look closer, never "
                       "as probabilities of corruption; and (d) answer each audit finding in writing, either adopted "
                       "or with the reason it was not.")

    heading(doc, "4. Credit in other public work")
    clause(doc, "4.1", "Any public work that uses the Paper's design, data or results credits the Paper's authors and "
                       "cites the Paper.")
    clause(doc, "4.2", "Wherever one party's Background IP or contribution is used, the other names them in a credits "
                       "line agreed in advance.")
    clause(doc, "4.3", "Each party gives the other [10] business days' written notice before publishing or presenting "
                       "anything that uses the other's Background IP or contribution, so credit and accuracy can be "
                       "checked.")

    heading(doc, "5. CartelNet  [delete if recital D does not apply]")
    clause(doc, "5.1", "Within [14] days of signing, cartelnet.org will add a credits section that names its authors "
                       "and contributors, cites the Paper, and states its data dates as in 3.4(a).")
    clause(doc, "5.2", "Its \"locked protocol\" and \"pre-registered\" wording will be corrected to match the project's "
                       "own record (papers/cartel-screening/DEVIATIONS.md), or supported by a dated record.")
    clause(doc, "5.3", "CartelNet will not use Crisci Background IP except under a license under section 7.")

    heading(doc, "6. Data and infrastructure")
    clause(doc, "6.1", "Crisci may keep using the PROZORRO account through his existing role for [six months] from "
                       "signing, or until he moves his work to his own account, whichever comes first.")
    clause(doc, "6.2", "Warehouse costs of Crisci's workloads (the scheduled refresh and the platform's queries, "
                       "identified by their query tags) are [paid by Crisci at the account's actual price per "
                       "credit, capped at $[amount] a month] [or: carried by MacFarlane as his contribution]. "
                       "MacFarlane will give Crisci a monthly usage figure for those queries.")
    clause(doc, "6.3", "Neither party alters or deletes the other's objects. Crisci writes only to PROZORRO.DEV "
                       "objects whose names begin with MC_; MacFarlane does not modify them.")
    clause(doc, "6.4", "Crisci may export copies of his MC_ objects at any time. MacFarlane gives [30] days' written "
                       "notice before revoking Crisci's access or closing the account.")
    clause(doc, "6.5", "Credentials are never shared between the parties, written into code or sent in messages.")
    clause(doc, "6.6", "The salt used to hash contact and file identifiers stays with MacFarlane. If the parties agree "
                       "to use the hashed identity links in the Integrity Console, MacFarlane provides them as a "
                       "documented derived table, refreshed on an agreed schedule, under section 7.")

    heading(doc, "7. Commercial use")
    clause(doc, "7.1", "The Integrity Console is Crisci's. MacFarlane has no rights in it or its revenue except under a "
                       "separate signed license.")
    clause(doc, "7.2", "CartelNet and MacFarlane's pipeline are MacFarlane's. Crisci has no rights in them or their "
                       "revenue except under a separate signed license.")
    clause(doc, "7.3", "If either party wants to use the other's components commercially, the parties will negotiate "
                       "in good faith one of: (a) a non-exclusive license for a fixed fee or for [ ]% of net revenue "
                       "attributable to the licensed component; or (b) a joint venture with an equity split of "
                       "[ ] / [ ], set in a separate agreement. Until one is signed, there is no commercial use of "
                       "the other's components.")
    clause(doc, "7.4", "Neither party will present the other's work as their own, or imply the other's endorsement, in "
                       "sales material, pitches, applications or publications.")

    heading(doc, "8. Working together")
    clause(doc, "8.1", "Integration is through data, not merged code: an agreed and documented table or view, with each "
                       "party keeping its own repository.")
    clause(doc, "8.2", "Before showing users a signal that comes from the other party, each party checks it against "
                       "independent outcomes and labels how well it held up.")
    clause(doc, "8.3", "Joint Results are owned jointly. Each party may use them for research with credit. Commercial "
                       "use is only under section 7.")

    heading(doc, "9. Personal data and confidentiality")
    clause(doc, "9.1", "Names of natural persons (officers, founders, sole traders) are shown only where lawful and are "
                       "pseudonymized by default, following Ukraine's personal-data law and the GDPR where it "
                       "applies.")
    clause(doc, "9.2", "Each party keeps the other's non-public code, data, credentials and plans confidential during "
                       "this agreement and for [two] years after it. Public data and published results are not "
                       "confidential.")

    heading(doc, "10. Universities, employers and funders")
    clause(doc, "10.1", "Crisci was employed by New College of Florida (NCF) during at least part of this work [confirm "
                        "dates]. NCF Regulation 1-1015 (Inventions and Works) gives NCF works made with \"College "
                        "support\" and leaves works made through \"independent efforts\" with their creator. Works "
                        "meant to disseminate research results, such as papers and articles, are not treated as "
                        "College-supported. Before any license, assignment, revenue share or equity under section 7 "
                        "takes effect, Crisci will obtain NCF's written confirmation that it claims no interest in "
                        "the Integrity Console, or an agreement with NCF. The regulation bars a creator from "
                        "licensing or assigning work NCF has an interest in without NCF's written consent.")
    clause(doc, "10.2", "MacFarlane will confirm in writing whether any university, employer, grant or program, "
                        "including any capstone program, has rights in CartelNet or his pipeline, and will obtain any "
                        "consent needed before section 7.")
    clause(doc, "10.3", "Nothing here affects the rights of other co-authors of the Paper or of other project papers.")

    heading(doc, "11. Disputes")
    clause(doc, "11.1", "A party raises a dispute in writing. The parties meet within 14 days. If it is not resolved "
                        "within 30 days, they try non-binding mediation with a mediator both accept before any legal "
                        "action. This agreement is governed by the law of [the State of Florida, USA].")

    heading(doc, "12. Ending this agreement")
    clause(doc, "12.1", "Either party may end this agreement with 30 days' written notice. On ending, each party keeps "
                        "its Background IP; sections 3, 4 and 9 continue; licenses continue on their own terms; Joint "
                        "Results stay jointly owned; and access ends as in 6.4.")
    clause(doc, "12.2", "This is the whole agreement on these subjects. Changes are valid only in writing signed by "
                        "both parties.")

    heading(doc, "Signatures")
    for name in ("Mark Crisci", "Matthew R. MacFarlane"):
        para(doc, f"{name}", bold=True, before=14, after=0)
        para(doc, "Signature: ______________________________     Date: ____________", after=4)

    doc.add_page_break()
    heading(doc, "Schedule A. Crisci Background IP (as of 24 November 2026)")
    for t in (
        "The Integrity Console platform: API, web application, tests, regression baseline, documentation.",
        "The research console (Streamlit) and its Tender X-ray.",
        "Analysis code: data pipelines, studies and document builders in Crisci's private repository.",
        "Write-ups: the audits of the Paper and the later contribution write-ups, including the money estimate.",
        "Data built by Crisci: the competition-authority register rebuilt from 265 weekly snapshots, the "
        "company-register owner and entity tables, derived tables in data/gold, and the PROZORRO.DEV objects "
        "whose names begin with MC_.",
        "The scheduled refresh: the Prozorro feed sync, the weekly register job and the monthly owner job.",
        "Pitch, video script and other business material for the Integrity Console.",
        "The audit scripts and notes on Crisci's local branch mark/audit (not pushed to any shared repository).",
    ):
        bullet(doc, t)

    heading(doc, "Schedule B. MacFarlane Background IP  [to be completed by MacFarlane]")
    for t in (
        "The PROZORRO Snowflake account and its BRONZE, SILVER and GOLD objects, and the Prozorro load.",
        "The cartel-screening pipeline and its results (papers/cartel-screening).",
        "Snapshots and archives in his Google Cloud project.",
        "CartelNet, to the extent he created it.",
        "[Anything else.]",
    ):
        bullet(doc, t)

    heading(doc, "Schedule C. Points to settle before signing")
    for t in (
        "Author order after first author, and the contributions statement (3.1, 3.2).",
        "Whether recital D and section 5 apply.",
        "Warehouse access period and who pays for Crisci's workloads (6.1, 6.2).",
        "License model, percentage or equity split, if any commercial use is wanted (7.3).",
        "Credits wording for the Paper, CartelNet and the Integrity Console (4.2, 5.1).",
        "NCF's written confirmation, and MacFarlane's institutional confirmation (10.1, 10.2).",
        "Governing law (11.1).",
    ):
        bullet(doc, t)

    doc.save(OUT)
    # Not the proprietary notice: this draft is meant to be read, marked up and signed by both parties.
    plainify(OUT, notice="Draft for discussion between Mark Crisci and Matthew R. MacFarlane, 24 November 2026. "
                         "Not legal advice.")
    print(f"wrote {OUT}")


def main():
    build()


if __name__ == "__main__":
    main()
