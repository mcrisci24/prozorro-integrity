# © 2026 Mark Crisci. All rights reserved. Proprietary and confidential; see LICENSE.
"""Render the standing of results as a Word document, in Mark's voice.

This is the "what do I actually have" document. Everything in it is reproducible from the
scripts under data/ and is documented in docs/cartel/C1 through C6. Figures are copied from
the result artefacts, not retyped from memory; the provenance column in each table says
which script produced them.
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

OUT = DELIV / "Mark_Crisci_Results_To_Date.docx"

INK = RGBColor(0x00, 0x00, 0x00)
GREY = RGBColor(0x00, 0x00, 0x00)
GREEN = RGBColor(0x00, 0x00, 0x00)
RED = RGBColor(0x00, 0x00, 0x00)
AMBER = RGBColor(0x00, 0x00, 0x00)


def shade(cell, hexcolor: str) -> None:
    return  # plain documents: no cell shading
    el = OxmlElement("w:shd")
    el.set(qn("w:val"), "clear")
    el.set(qn("w:fill"), hexcolor)
    cell._tc.get_or_add_tcPr().append(el)


def setup(doc: Document) -> None:
    s = doc.sections[0]
    s.page_width, s.page_height = Inches(8.5), Inches(11)
    s.left_margin = s.right_margin = Inches(0.9)
    s.top_margin = s.bottom_margin = Inches(0.85)

    n = doc.styles["Normal"]
    n.font.name = "Times New Roman"
    n.font.size = Pt(10.5)
    n.font.color.rgb = INK
    n.paragraph_format.space_after = Pt(8)
    n.paragraph_format.line_spacing = 1.12

    for name, size, space_before, bold in (
            ("Heading 1", 15, 20, True), ("Heading 2", 12, 16, True),
            ("Heading 3", 10.5, 12, True)):
        st = doc.styles[name]
        st.font.name = "Times New Roman"
        st.font.size = Pt(size)
        st.font.bold = bold
        st.font.color.rgb = INK
        st.paragraph_format.space_before = Pt(space_before)
        st.paragraph_format.space_after = Pt(5)
        st.paragraph_format.keep_with_next = True


def para(doc, text="", style=None, bold=False, italic=False, size=None,
         color=None, space_after=None):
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
    return p


def h1(doc, text):
    p = doc.add_paragraph(style="Heading 1")
    p.add_run(text)
    return p


def h2(doc, text):
    p = doc.add_paragraph(style="Heading 2")
    p.add_run(text)
    return p


def rich(doc, parts, style=None, space_after=None):
    p = doc.add_paragraph(style=style)
    for text, bold in parts:
        p.add_run(text).bold = bold
    if space_after is not None:
        p.paragraph_format.space_after = Pt(space_after)
    return p


def bullet(doc, parts):
    if isinstance(parts, str):
        parts = [(parts, False)]
    p = doc.add_paragraph(style="List Bullet")
    for text, bold in parts:
        p.add_run(text).bold = bold
    p.paragraph_format.space_after = Pt(5)
    p.paragraph_format.left_indent = Inches(0.28)
    return p


def table(doc, headers, rows, widths, fontsize=8.5):
    t = doc.add_table(rows=1, cols=len(headers))
    t.style = "Table Grid"
    t.alignment = WD_TABLE_ALIGNMENT.LEFT
    t.autofit = False
    for i, w in enumerate(widths):
        t.columns[i].width = Inches(w)
    hdr = t.rows[0].cells
    for i, h in enumerate(headers):
        hdr[i].width = Inches(widths[i])
        shade(hdr[i], "EFEFEF")
        pr = hdr[i].paragraphs[0]
        pr.paragraph_format.space_after = Pt(2)
        pr.paragraph_format.space_before = Pt(2)
        run = pr.add_run(h)
        run.bold = True
        run.font.size = Pt(fontsize)
    for row in rows:
        cells = t.add_row().cells
        for i, v in enumerate(row):
            cells[i].width = Inches(widths[i])
            pr = cells[i].paragraphs[0]
            pr.paragraph_format.space_after = Pt(2)
            pr.paragraph_format.space_before = Pt(2)
            txt = str(v)
            run = pr.add_run(txt.lstrip("*"))
            run.bold = txt.startswith("*")
            run.font.size = Pt(fontsize)
    doc.add_paragraph().paragraph_format.space_after = Pt(4)
    return t


def callout(doc, label, text, color):
    p = doc.add_paragraph()
    r = p.add_run(label + "  ")
    r.bold = True
    r.font.color.rgb = color
    r.font.size = Pt(10)
    p.add_run(text).font.size = Pt(10)
    p.paragraph_format.left_indent = Inches(0.18)
    p.paragraph_format.space_after = Pt(9)
    return p


def build() -> None:
    doc = Document()
    setup(doc)

    para(doc, "Where the work stands", size=19, bold=True, space_after=2)
    para(doc, "Prozorro procurement corruption: results to date", size=12, color=GREY,
         space_after=2)
    para(doc, "Mark Crisci  |  29 October 2026, updated after the meeting with Roman",
         size=9.5, color=GREY, space_after=14)

    # ------------------------------------------------------------- summary
    h1(doc, "The short version")
    para(doc,
         "We set out to name corrupt companies and the officials who work with them. After "
         "twenty to thirty different attempts, that is not possible with public data: "
         "individuals are redacted in court decisions, the corruption register carries no "
         "company identifier, and Ukraine has issued zero criminal convictions for bid "
         "rigging in fourteen years. What the data does support is a set of clear patterns, "
         "some negative and some positive, about how the system fails and where it works. "
         "Following Roman's suggestion on 29 October, this version turns those patterns into "
         "seven working mechanisms that AMCU, DASU, Prozorro, law enforcement or NGOs could "
         "use. Sections 15 and 16 are the patterns and the recommendations, and section 17 "
         "is the work from the 5 November meeting: which buyers award to the pairs, how "
         "spread out each buyer's business is, which buyers favour suppliers, and whether "
         "winners subcontract to the firms they beat. "
         "Everything before them is the evidence.")

    table(doc,
          ["", "Result", "Status"],
          [["1", "Firms that repeatedly bid on the same lots share an owner 24x more often "
                 "than the same firms paired with others, and AMCU has found both firms "
                 "guilty in 1 of every 10 of the strongest pairs, against 1 in 83",
            "*New finding"],
           ["2", "Commonly-owned pairs are the only two bidders on 60% of their shared "
                 "lots, against 15% for everyone else", "*New finding"],
           ["3", "A method that recovers the violation codes DASU stopped recording, at "
                 "0.836 micro F1", "*New method"],
           ["4", "Fourteen named categories of post-2024 violation, six with no code in the "
                 "official dictionary", "*New typology"],
           ["5", "What auditors find has shifted, not just how they record it", "*New finding"],
           ["6", "The linkage layer: findings to companies to owners", "*Tooling"],
           ["7", "4,859 sanctioned firms labelled by outcome, eligibility and "
                 "whether their owners reincorporated", "*New deliverable"],
           ["8", "Two interactive views of the ownership and co-bidding structure",
            "*Tooling"],
           ["9", "Zero criminal convictions for bid rigging in 110.9 million court "
                 "documents, and procurement convictions for related crimes do not reach "
                 "our pairs", "*New finding"],
           ["10", "The national corruption register is mostly late paperwork and cannot be "
                  "joined to companies", "*New finding"],
           ["11", "A forecasting model of AMCU sanctions that mostly predicts firm size, "
                  "not collusion", "Negative result"],
           ["12", "Claims that did not survive checking, nine of them mine", "Corrections"],
           ["13", "Negative results, each closing a line of enquiry", "Negative results"],
           ["14", "Infrastructure: 48.3% of the raw table is invisible to a normal query, "
                  "twelve GOLD signals are empty, and the AMCU data is now in Snowflake",
            "*Infrastructure"],
           ["15", "Eight patterns in the evidence, five negative and three positive",
            "*Synthesis"],
           ["16", "Seven recommendations for the Ukrainian system", "*Recommendations"],
           ["17", "Buyers: who awards to the pairs, how spread out each buyer's awards "
                  "are, who favours suppliers, cheapest or "
                  "familiar, subcontracting, and wins inside AMCU exclusion windows",
            "*New finding"],
           ["18", "Sanctions, war-critical industries, look-into-it rules and a company "
                  "review score", "*New finding"],
           ["19", "How well the models work: model types, full diagnostics on held-out data, and which "
                  "models became dashboard tools (Tender X-ray, batch DASU coding)", "*Methods"]],
          [0.35, 4.95, 1.4])

    callout(doc, "The seven recommendations in one line each:",
            "(1) review automatically when two bidders on the same lot share an owner; "
            "(2) check every bidder automatically against AMCU's full history, as Article 17 "
            "already requires; (3) give AMCU a proactive screen for the quiet markets where "
            "nobody complains; (4) give DASU an assistant that restores the violation codes "
            "and update the 2018 dictionary; (5) connect the four registers with company "
            "identifiers and a referral trail; (6) give DASU a favouritism indicator; "
            "(7) make subcontracting visible and give small firms a confidential way to "
            "report a middleman. The first, second, fourth and sixth are built or mostly "
            "built.", GREEN)

    # ------------------------------------------------------------- finding 1
    h1(doc, "1. Recurring co-bidders share owners 24 times more often than chance")
    para(doc, "New empirical finding. This is the strongest single result.", italic=True,
         color=GREY, space_after=9)
    rich(doc, [("The professor asked whether the same rings of companies bid together "
                "repeatedly, and flagged the confound himself: repeated co-bidding is equally "
                "consistent with two firms being genuine rivals in a thin market. So the test "
                "has to be repeated co-bidding ", False),
               ("plus", True),
               (" something competition would not explain. Shared ownership is that something.",
                False)])
    para(doc,
         "Across the screen window there are 775,076 pairs of in-scope firms that bid on at "
         "least one of the same lots, 265,882 that met on two or more, and 150,994 that met on "
         "three or more, spanning 38,691 distinct firms. Joining those recurring pairs to the "
         "6,262,548-record ownership layer of the state register:")
    table(doc,
          ["National cap on the owner name", "Recurring pairs", "Share an owner",
           "Random re-pairing, same firms", "Ratio"],
          [["None", "90,085 usable", "*0.546%", "0.022%", "*24.3x"],
           ["Name on 50 firms or fewer", "80,592", "*0.342%", "0.002%", "*195x"],
           ["Name on 10 firms or fewer", "73,083", "*0.257%", "0.000%", "no control hits"]],
          [2.1, 1.25, 1.1, 1.65, 0.85])
    rich(doc, [("Fisher exact p = 1.5e-91. ", True),
               ("Two controls were run and the second is the one to quote. Control A is random "
                "pairs from all 60,996 firms that cleared the screen. Control B re-pairs the "
                "ring firms themselves at random, which holds the firm population fixed and "
                "breaks only the co-bidding structure, so the result cannot be an artefact of "
                "ring firms being busier and better documented. The effect survives it.",
                False)])
    para(doc,
         "The name-collision cap cuts the numerator roughly in half, 492 pairs to 188, while "
         "cutting the control to zero. That is the right direction: common Ukrainian names "
         "were inflating both sides, and removing them sharpens the result rather than "
         "dissolving it.")
    rich(doc, [("The same name is not always the same person, and this was tested. ", True),
               ("The owner field is a person's full three-part name, and some Ukrainian "
                "names are very common. 170 of the 188 pairs are linked by the full name "
                "(surname, first name and patronymic), and the median shared name has only "
                "two variants in the whole register. 9 pairs rest on a name too common to "
                "carry the claim and are flagged. Restricting to the rarest names makes the "
                "AMCU result stronger, 8.8x instead of 8.4x, which is the opposite of what "
                "name collisions would do.", False)])
    rich(doc, [("Four caveats that belong in any write-up. ", True),
               ("99.45% of recurring pairs share no owner at all, so this is a strong signal "
                "when present and not a common feature of repeat co-bidding. Only 90,085 of "
                "150,994 pairs have both firms in the register, and sole traders have no "
                "founder records, so the dropouts are not random. The dose response is weak "
                "and not monotonic: 0.48% at three shared lots, 0.64% at six to nine, back to "
                "0.54% above ten. And the largest pair shares 12,162 lots, which is "
                "framework-agreement structure rather than 12,162 competitive encounters, so "
                "pair counts rank and do not count.", False)])
    para(doc,
         "It says co-bidding and shared ownership are strongly associated, which is the "
         "mechanical precondition for the bid-rotation story. It does not say these pairs "
         "colluded. Common ownership between two bidders is a disclosure and competition-law "
         "question in its own right, and the register cannot tell a holding structure from a "
         "cartel. The next step is the 188 pairs that survive the strictest cap, small enough "
         "to read by hand against the AMCU register. That reading is now done and is the next "
         "section.")

    h2(doc, "Reading the 188 pairs by hand: AMCU has already adjudicated a tenth of them")
    para(doc,
         "The 24x result says recurring co-bidders share owners more often than chance. It "
         "does not say whether those pairs are anything. 188 pairs survive the strictest name "
         "cap, which is small enough to read one at a time, so I did. The comparison below is "
         "against all 150,994 recurring pairs rather than against all firms, because those "
         "are the pairs this set was drawn from.")
    table(doc,
          ["", "This set of 188", "All recurring pairs", "Ratio", "p"],
          [["*Both firms sanctioned by AMCU", "*10.11% (19 of 188)", "1.21%", "*8.4x",
            "*2.8e-12"],
           ["Either firm sanctioned", "20.21%", "16.63%", "1.2x", "0.20"]],
          [2.4, 1.3, 1.5, 0.85, 0.95])
    para(doc,
         "In plain terms: normally about 1 recurring pair in 83 has both firms found guilty "
         "by AMCU. Among the 188 pairs that share an owner it is about 1 in 10. These "
         "numbers are reproduced exactly from the views in the Snowflake DEV schema "
         "(MC_V_HEADLINE), so Matt and Peter can check them without my local files.")
    rich(doc, [("The two lines say different things and only the first is a result. ", True),
               ("Either firm being sanctioned is not enrichment: 20.21% against a 16.63% base "
                "rate at p = 0.20, which is what you expect from sanctioned firms simply "
                "being active bidders. Both firms being sanctioned is a different matter. "
                "AMCU adjudicating both members of a pair is what a bid-rigging case between "
                "two parties looks like, and the ownership screen selects those pairs at "
                "eight times the base rate. That is independent confirmation from a source "
                "the screen never saw: the screen is built from Prozorro bidding and the "
                "state ownership register, and the AMCU register is a separate adjudicated "
                "record.", False)])

    para(doc, "What the pairs actually are", space_after=4)
    doc.paragraphs[-1].runs[0].bold = True
    bullet(doc, [("78% are not concealment. ", True),
                 ("146 of 188 pairs have firm names sharing a token, for example ATIS+1 and "
                  "ATYSBUD. Two firms in an openly named group bidding on the same lots is a "
                  "competition-law question, but nobody is hiding anything. 42 pairs look "
                  "unrelated on their face, and those are the ones worth reading.", False)])
    bullet(doc, [("They are pairs, not rings, and that answers the question as asked. ", True),
                 ("Over the pair graph there are 179 connected groups. 172 are a single pair "
                  "of firms, five are groups of three, two are groups of four. The largest "
                  "cluster in the entire set is four firms, and one firm appears in three "
                  "pairs at most. At this threshold the structure is dyadic, so the \"same "
                  "ring of companies always submitting bids together\" picture is not what "
                  "shared ownership produces.", False)])
    bullet(doc, [("Ten pairs put a public body opposite a private firm, ", True),
                 ("nine of them with unrelated names. Two regional state road enterprises "
                  "each share a person with a private road builder. A state expert "
                  "organisation shares one with a private design firm, a district hospital "
                  "with a private diagnostic laboratory, a municipal heat utility with a "
                  "private energy firm, and a municipal single-customer service, a body whose "
                  "function is to run procurement, with a private firm it co-bids against. "
                  "This category was in no summary statistic. It came out of reading the "
                  "rows.", False)])
    bullet(doc, [("The link is a person, not a holding company. ", True),
                 ("179 pairs share a natural person, 4 share a corporate parent, 5 share "
                  "both. No pair involves a sole trader, so the identifier coverage gap does "
                  "not affect this set. 24 pairs include a firm since dissolved. The "
                  "strongest single case by volume is a 1993-registered commercial firm and a "
                  "2009-registered construction company that met on 61 lots while sharing an "
                  "owner whose name appears on four firms nationally.", False)])
    callout(doc, "What this is not:",
            "188 is 0.12% of 150,994 recurring pairs. This is a small, high-purity set, not "
            "a map of the market. The 8.4x says the screen selects something real; it says "
            "nothing about the other 99.88%, and it is not a basis for any claim about how "
            "common this is. Shared ownership is also not proof of rigging, and in the 78% "
            "with related names the common ownership is disclosed rather than concealed.",
            AMBER)

    doc.add_page_break()
    h1(doc, "2. Commonly-owned pairs are usually the only two bidders on the lot")
    para(doc, "New empirical finding, and the direct answer to the proxy-competition "
              "question.", italic=True, color=GREY, space_after=9)
    para(doc,
         "The question is whether a group runs a second company so a lot has two bidders on "
         "paper and one real one. That has a signature: one firm wins nearly everything the "
         "pair enters together, those lots have few bidders, and the losing bid sits a "
         "steady margin from the winning one. A warehouse query returned the per-lot "
         "outcome for all 150,994 recurring pairs, so each of the three can be measured "
         "against a base rate rather than asserted.")
    callout(doc, "The base rate is the warning.",
            "Among pairs that won three or more of their shared lots between them, 35.9% "
            "are fully one-sided, meaning one firm took every single one. One-sidedness is "
            "ordinary. Markets have strong firms and weak firms, so the only question that "
            "matters is whether commonly-owned pairs are more one-sided than comparable "
            "pairs that are not.", AMBER)

    para(doc, "Signature 1: one firm takes everything", space_after=4)
    doc.paragraphs[-1].runs[0].bold = True
    table(doc,
          ["Comparison", "Shares an owner", "Does not", "Ratio", "p"],
          [["*Raw, against all other pairs", "*56.4%", "35.9%", "*1.57x", "*7.1e-06"],
           ["Met on 3 to 5 lots", "71.8%", "53.4%", "1.34x", "0.024"],
           ["Met on 6 to 12 lots", "59.6%", "35.5%", "1.68x", "0.0011"],
           ["Met on 13 or more lots", "32.3%", "15.5%", "2.08x", "0.021"],
           ["Both firms the same size tier", "37.1%", "28.0%", "1.33x", "0.258"],
           ["One size tier apart", "54.0%", "42.5%", "1.27x", "0.115"],
           ["*Two or more size tiers apart", "*85.7%", "56.8%", "*1.51x", "*0.0018"]],
          [2.3, 1.25, 0.95, 0.8, 0.95])
    rich(doc, [("Read the bottom three rows before quoting the first. ", True),
               ("The raw 1.57x is partly a composition effect: 49 of the 188 pairs span two "
                "or more size tiers, and a large firm beats a small one whether or not they "
                "are connected. Matched on size the effect is only significant where the "
                "gap is widest, 85.7% against 56.8%. The same-tier and one-tier strata "
                "point the same way at 1.33x and 1.27x but do not reach significance on 35 "
                "and 50 pairs, which is underpowered rather than null. Matched on how often "
                "the pair met, which is the other obvious confound, the effect holds in "
                "every band.", False)])

    para(doc, "Signature 2: they are frequently the only two in the room", space_after=4)
    doc.paragraphs[-1].runs[0].bold = True
    rich(doc, [("This is the strongest result in the set and it needs no matching. ", True),
               ("Across the lots each pair bid on together, the share that had exactly two "
                "bidders is a ", False),
               ("median of 60% for pairs that share an owner against 15.4% for everyone "
                "else", True),
               (", means of 0.562 and 0.286, Mann-Whitney p = 7.5e-18. Commonly-owned pairs "
                "are usually the only two bidders on the lot. That is precisely the "
                "arrangement that turns a would-be single-bidder procurement into a "
                "competitive-looking one.", False)])

    para(doc, "Signature 3: their prices sit closer together", space_after=4)
    doc.paragraphs[-1].runs[0].bold = True
    para(doc,
         "The median ratio between the two firms' bid amounts is 1.022 for pairs sharing an "
         "owner against 1.066 for everyone else, Mann-Whitney p = 0.018. A 2.2% gap rather "
         "than 6.6%. This is the weakest of the three, resting on 43 pairs with usable "
         "amounts on both sides, and the direction needs care: bids close together can mean "
         "genuine competition as easily as a cover bid placed just above the intended "
         "winner. Taken alone it proves nothing. Taken with the other two it fits.")
    callout(doc, "What the three together say:",
            "pairs that share a rare owner are usually the only two bidders on their shared "
            "lots, one of them wins nearly all of those lots, and their prices are close. "
            "That is the shape of staged competition. It is still a shape and not a "
            "finding of fact: the register cannot see intent, and a holding group whose two "
            "subsidiaries genuinely both bid would look similar. The 19 pairs AMCU has "
            "already adjudicated are the ones where someone with subpoena power reached a "
            "conclusion.", GREEN)

    # ------------------------------------------------------------- finding 2
    doc.add_page_break()
    h1(doc, "3. Recovering the violation codes DASU stopped recording")
    para(doc, "New method, with measured accuracy.", italic=True, color=GREY, space_after=9)
    para(doc,
         "The state audit service recorded a violation type as a multi-label array until it "
         "stopped. Measured across 76,000 monitorings, the share of violation findings "
         "carrying a specific code runs 84.5% in 2024Q1, 84.3% in Q2, 81.1% in Q3, then 3.4% "
         "in Q4 and effectively zero from 2025 onward. The narrative did not stop; it grew, "
         "from about 6,100 characters per finding in early 2023 to about 9,000 now. That "
         "leaves 10,736 post-break conclusions that found a violation and carry no code, "
         "roughly 91 million characters of Ukrainian legal text.")
    table(doc,
          ["Quarter", "Findings with a violation", "Carrying a code", "Share coded",
           "Mean characters"],
          [["2024 Q1", "1,699", "1,435", "*84.5%", "7,256"],
           ["2024 Q2", "1,590", "1,340", "*84.3%", "7,853"],
           ["2024 Q3", "1,537", "1,246", "*81.1%", "7,715"],
           ["2024 Q4", "1,427", "49", "*3.4%", "8,088"],
           ["2025 Q1", "1,782", "2", "*0.1%", "7,994"],
           ["2025 Q4", "1,652", "0", "*0.0%", "9,193"],
           ["2026 Q2", "883", "0", "*0.0%", "9,010"]],
          [0.95, 1.85, 1.3, 1.0, 1.4])
    rich(doc, [("A six-stage pipeline recovers them, and the October break makes the accuracy "
                "measurable for free: score the method on the period where DASU's own codes "
                "still exist. Trained on 11,301 labelled conclusions over 19 codes, with a "
                "temporal holdout (train before 2023-10-01, test after, because the real "
                "application is extrapolation forward in time): ", False),
               ("micro F1 0.836, macro F1 0.648, at least one correct code on 92.5% of "
                "documents", True),
               (". Random cross-validation gives 0.87 and is the optimistic number; the "
                "temporal one is what to quote. Applied to all 10,736, ", False),
               ("87.1% receive at least one code", True),
               (", at 1.44 codes per coded document against 1.56 actual before the break.",
                False)])
    callout(doc, "Checked against an LLM:",
            "on 60 blind holdout documents an LLM scored 0.857 micro F1 against the "
            "baseline's 0.878 on the same documents. A 0.021 gap at n=60 is noise, so there "
            "is no case for paying for 10,736 API calls. The cheap method is the right "
            "method.", GREEN)

    # ------------------------------------------------------------- finding 3
    h1(doc, "4. Fourteen named categories, and what the 2018 dictionary cannot describe")
    para(doc, "New typology. This answers the primary directive from the last meeting.",
         italic=True, color=GREY, space_after=9)
    para(doc,
         "The directive was to dig into the data, find where the investigative material is, "
         "get it out of Ukrainian, and have a model come up with categories. Topic modelling "
         "over the post-break text produced 14 groupings; a model then named and defined each "
         "one, tied it to the statute it turns on, and judged whether the official 2018 "
         "dictionary covers it.")
    table(doc,
          ["Category", "Docs", "Share", "Best official code covers",
           "In the dictionary", "Proximity to favouritism"],
          [["Tender documentation non-compliant", "2,540", "23.7%", "45%", "yes", "indirect"],
           ["Discrepancy notice not issued", "1,419", "13.2%", "68%", "*no", "*direct"],
           ["Construction price build-up wrong", "1,040", "9.7%", "82%", "*no", "*direct"],
           ["Prices published unreadably", "971", "9.0%", "97%", "yes", "indirect"],
           ["Winner not disqualified", "897", "8.4%", "93%", "yes", "*direct"],
           ["Construction contract terms defective", "601", "5.6%", "24%", "*no", "formal"],
           ["Ukraine Facility conditions breached", "546", "5.1%", "31%", "*no", "*direct"],
           ["Announcement data inaccurate", "503", "4.7%", "52%", "yes", "indirect"],
           ["Auditor request unanswered", "446", "4.2%", "51%", "yes", "indirect"],
           ["Localisation requirement unverified", "417", "3.9%", "70%", "*no", "*direct"],
           ["Unjustified off-system contracting", "389", "3.6%", "90%", "yes", "*direct"],
           ["E-catalogue threshold avoided", "369", "3.4%", "80%", "yes", "*direct"],
           ["Expected value justification missing", "356", "3.3%", "41%", "*no", "indirect"],
           ["Invalid electronic signature", "242", "2.3%", "51%", "*no", "formal"]],
          [2.15, 0.6, 0.6, 1.25, 0.95, 1.15], fontsize=8)
    rich(doc, [("Coverage is reported two ways, because the two tests are far apart and only "
                "one is reproducible. ", True),
               ("Under the pre-registered test, no official code reaching 40% of a topic: ",
                False),
               ("2 categories, 1,147 documents, 10.7%", True),
               (". Under the judgement test, no code's distinctive terms referring to the "
                "subject matter at all: ", False),
               ("7 categories, 4,621 documents, 43.0%", True),
               (". The gap is the difference between asking whether a code is assigned and "
                "asking whether one exists.", False)])
    para(doc,
         "The clearest single case is the electronic-signature category: 242 conclusions about "
         "whether a signature met the standard in Law 2155, and the best label the dictionary "
         "offers is corruptionAwarded, a code about who won the tender. A taxonomy frozen in "
         "2018 cannot describe procurement governed by the Ukraine Facility agreement ratified "
         "in June 2024, or by the local-content regime in force from 2022.")
    rich(doc, [("The categories are graded by how close they sit to favouritism, because "
                "asking only whether each was \"corruption relevant\" returned yes for 12 of "
                "14 and was useless. ", False),
               ("Direct, where the violation determines who wins or what they are paid: 7 "
                "categories, 47.3%. Indirect, where it obscures the record oversight relies "
                "on: 5 categories, 44.9%. Formal, neither: 2 categories, 7.9%.", True),
               (" Only the direct group should feed a screening model.", False)])

    # ------------------------------------------------------------- finding 4
    doc.add_page_break()
    h1(doc, "5. What auditors find has shifted, not just how they record it")
    para(doc, "New finding, and the one nobody was looking for.", italic=True, color=GREY,
         space_after=9)
    para(doc,
         "The obvious reading of the October 2024 break is administrative: DASU stopped filling "
         "in a field. If that were all, the recovered labels would match the pre-break mix. "
         "They do not. Raw classify-and-count is biased whenever the classifier is imperfect, "
         "so the figures below are corrected with adjusted classify-and-count, using true and "
         "false positive rates from the temporal holdout. The correction matters: "
         "corruptionPublicDisclosure looks flat at 23.0% raw and is 32.6% corrected, because "
         "its recall is only 0.67.")
    table(doc,
          ["Violation code", "Before the break", "Raw count after", "Corrected after",
           "Move"],
          [["corruptionBiddingDocuments", "42.4%", "26.1%", "*21.4%", "*-21.0 pp"],
           ["corruptionCancelled", "13.9%", "3.1%", "*2.0%", "*-11.9 pp"],
           ["documentsForm", "14.4%", "2.0%", "*4.4%", "*-10.0 pp"],
           ["corruptionPublicDisclosure", "20.1%", "23.0%", "*32.6%", "*+12.4 pp"],
           ["corruptionAwarded", "39.4%", "44.5%", "36.7%", "-2.7 pp"],
           ["corruptionProcurementMethodType", "5.5%", "3.5%", "1.5%", "-4.0 pp"]],
          [2.3, 1.2, 1.2, 1.2, 0.95])
    rich(doc, [("Rank correlation of the two distributions is +0.636, p = 0.035. ", True),
               ("So the mix is related but not the same. Four codes move more than five points "
                "after correction, and the direction is consistent: away from "
                "tender-documentation defects and towards disclosure failures. That is a "
                "substantive change in what the auditor is finding, and it was hidden behind "
                "the missing labels.", False)])

    # ------------------------------------------------------------- linkage
    h1(doc, "6. The linkage layer: names, companies and the ownership graph")
    para(doc,
         "The audit findings are free text, so the people and companies in them have to be "
         "extracted before anything can be joined. Both routes now exist, and the company "
         "route is roughly three times denser than the person route.")
    table(doc,
          ["Quantity", "Value"],
          [["Owner records pulled from the state register", "*6,262,548 across 1,831,389 firms"],
           ["Findings naming an identifiable person", "22.3%"],
           ["Findings naming a company", "*68.4%"],
           ["Distinct companies named", "12,214, of which 2,453 carry an EDRPOU"],
           ["Direct finding-to-company edges", "*5,944"],
           ["People appearing in two or more monitorings", "1,039, of whom 858 hold a "
                                                           "registered company position"],
           ["Monitoring pairs joined by a shared person", "4,198"]],
          [3.1, 3.8])
    para(doc,
         "The recommended backbone is finding to company to owners to other companies, because "
         "an EDRPOU joins straight into the owner table and reaches far more of the corpus "
         "than person mentions do. One warning carried over from the ownership work: companies "
         "per recurring person is median 1, p90 30 and maximum 585. Nobody controls 585 "
         "companies. That is the common-name collision again, and any use of this layer has to "
         "cap by national name frequency first.")

    # ------------------------------------------------------- enforcement labels
    doc.add_page_break()
    h1(doc, "7. Every sanctioned firm labelled: outcome, eligibility, reincorporation")
    para(doc, "New deliverable. This is the professor's labelling request, done.",
         italic=True, color=GREY, space_after=9)
    para(doc,
         "He asked for the companies in the data to be labelled by what happened to them: "
         "found liable or cleared, still allowed to bid or not, and if barred whether the "
         "same people are bidding through other companies. All four now exist per firm in "
         "enforcement_status.csv, across 4,859 sanctioned firms.")
    table(doc,
          ["Outcome of the AMCU finding", "Firms", "Share"],
          [["Not appealed", "4,523", "93.1%"],
           ["Upheld on appeal", "280", "5.8%"],
           ["Annulled on appeal", "32", "0.7%"],
           ["Appealed, unclear", "22", "0.5%"],
           ["Remanded", "2", "0.0%"]],
          [3.0, 1.2, 1.2])
    rich(doc, [("878 firms, 18.1%, have more than one decision", True),
               (", the most against a single firm being 11. 268 have since been dissolved. "
                "Two cautions travel with this table. An AMCU decision is a regulator's "
                "competition-law finding and not a criminal conviction, and nothing should "
                "be written as one. And the annulled count rests on the same free-text "
                "field where two independent classifiers agree at Jaccard 0.27, so 32 is a "
                "point estimate on a quantity whose honest range is roughly 11 to 41.",
                False)])
    rich(doc, [("On eligibility there is no ban field, and there does not need to be one. ",
                True),
               ("Article 17 makes a finding of anti-competitive concerted actions in the "
                "previous three years a mandatory ground for refusing a bidder, so "
                "eligibility is derivable rather than looked up, and every firm now carries "
                "an exclusion-window end date. Whether they kept bidding is then an "
                "observation: of the 1,758 firms whose decision predates the end of the "
                "bidding extract, 370 appear in the co-bidding data at all and 76 entered a "
                "new co-bidding relationship after their own decision date. That is a floor "
                "and a poor one, because the extract ends in 2022 while decisions run to "
                "2026.", False)])

    h2(doc, "Reincorporation: the naive answer is yes and the controlled answer is no")
    para(doc,
         "556 sanctioned firms have owners who registered 802 new companies after the "
         "decision date, median 490 days after, 40% inside the first year. Presented alone "
         "that looks damning. It is not a result. People register companies all the time, "
         "and the owners of firms active enough to be caught are exactly the people who "
         "start more of them.")
    para(doc,
         "The control is the same person before and after their own decision, which holds "
         "their general appetite for starting companies fixed. It also has to respect the "
         "register snapshot: a firm sanctioned in 2025 has one year of observable afterward "
         "against a complete before, and counting both as equal windows guarantees a fall.")
    table(doc,
          ["Window", "Decisions on or before", "Firms", "Registered before",
           "Registered after", "Ratio", "Sign test"],
          [["2 years", "2024-09-20", "1,592", "516", "454", "*0.88x", "p = 0.044"],
           ["3 years", "2023-09-20", "1,157", "634", "458", "*0.72x", "p = 6.7e-06"],
           ["5 years", "2021-09-20", "856", "809", "474", "*0.59x", "p = 5.2e-14"]],
          [0.75, 1.5, 0.6, 1.1, 1.05, 0.65, 1.0])
    callout(doc, "Owners register fewer companies after being sanctioned, not more.",
            "The successor list is a prompt to look at individual cases, not evidence of "
            "systematic evasion, and the 556 must not be presented as such. One confound "
            "belongs with it: the ratio falls as the window lengthens and the longer "
            "windows straddle February 2022, so the 0.59x is partly a general collapse in "
            "company formation. The two-year window is the cleanest because both halves "
            "sit inside the war, and it reads 0.88x. Flat to slightly down is the "
            "defensible reading.", AMBER)

    # ------------------------------------------------------------------ tools
    h1(doc, "8. Two interactive views")
    para(doc,
         "ownership_network.html is the bipartite graph: 1,618 companies on the left, 740 "
         "owners and parent companies on the right, 2,376 register links between them. It "
         "is seeded from the 367 firms in the 188 pairs and extended to every other company "
         "those same people own, which is what makes successor companies visible. Each "
         "company carries a size tier from money won, its decision count, court outcome, "
         "public-body flag and post-sanction registration flag, with a shortlist panel and "
         "CSV export.")
    para(doc,
         "cobidding_pairs.html is the pair view. Drawing company-to-company lines inside "
         "the bipartite plot was a mistake: they land in the gutter behind the labels and "
         "nothing is readable. A pair is a relationship between exactly two firms, so a "
         "pair is a row. Each row shows both firms with their size tier and decision count, "
         "the win split as a bar, the lots they met on, and the owner that links them.")
    rich(doc, [("Reading it surfaced a pattern that was invisible in the aggregate. ", True),
               ("49 of the 188 pairs span two or more size tiers. Among them: a large firm "
                "entering 62 lots at a 69% win rate paired with a small firm entering 18 at "
                "zero, met on 23 lots; a large firm on 217 lots at 43% paired with one on 16 "
                "at zero, met on 13; a large firm on 265 lots at 73% paired with one on 13 "
                "at zero, met on 12. The sharpest is a pair of near-identically named firms, "
                "both sanctioned and one of them twice, where the smaller has entered 11 "
                "lots and won none of them.", False)])
    para(doc,
         "A small firm losing to a large one is ordinary, which is exactly why the size tier "
         "sits on the row next to the win rate rather than being hidden in a filter. What is "
         "not ordinary is winning nothing across a dozen or more encounters with the same "
         "partner you share an owner with. The per-lot query has since landed and the pair "
         "view now shows the real split over each pair's own shared lots; section 2 has "
         "the population comparison.")

    # ------------------------------------------------------- criminal route
    doc.add_page_break()
    h1(doc, "9. Ukraine does not prosecute bid rigging as a crime")
    para(doc, "New finding. It explains why the project has no criminal label, and it is "
              "not a data-access problem.", italic=True, color=GREY, space_after=9)
    para(doc,
         "The Unified State Register of Court Decisions is published as one archive per "
         "year. I downloaded all fourteen, 2013 to 2026: 110,933,994 documents. Every case "
         "carries a justice kind and a cause category, and the category list includes "
         "procurement violations and anti-competitive concerted action, so we can ask "
         "directly which branch of the courts hears a bid-rigging case.")
    table(doc,
          ["", "Count"],
          [["Procurement and anti-competitive cases, 2013 to 2026", "17,746"],
           ["  heard in commercial courts (mostly appeals against AMCU)", "6,995"],
           ["  heard in administrative courts", "10,739"],
           ["  criminal-branch documents (all interim or procedural)", "10"],
           ["*  criminal convictions", "*0"],
           ["All criminal verdicts in the same courts and years", "1,326,658"],
           ["  of which for offences involving an undue advantage (bribery)", "15,289"]],
          [4.9, 1.6])
    rich(doc, [("The courts prosecute corruption in volume. Bid rigging does not arrive as a "
                "criminal charge. ", True),
               ("Ukraine handles it as a competition matter: AMCU decides and fines, and "
                "appeals go to commercial court. That is broadly how the EU handles it too. "
                "It is a routing decision, not evidence of a cover-up.", False)])
    rich(doc, [("Are the judges bought? Testable at one stage only. ", True),
               ("Of 424 AMCU decisions appealed to court, 392 were decided either way and "
                "358 were upheld, 91.3%. That is not what systematic purchase of judges at "
                "the appeal stage looks like. It says nothing about the cases AMCU never "
                "opens.", False)])

    h2(doc, "Convictions for related crimes, joined to our firms")
    para(doc,
         "A procurement fraud can be charged as embezzlement, fraud, abuse of office or "
         "bribery instead of bid rigging. So I downloaded the full text of every criminal "
         "verdict since 2016 in those offence groups, 43,477 verdicts, and read them with "
         "explicit text rules: does the verdict concern public procurement, did it end in "
         "conviction, and which companies and Prozorro tender numbers does it quote. "
         "Individuals are redacted in the published texts, and I made no attempt to "
         "identify them. The link is always to a company.")
    table(doc,
          ["Step", "Count"],
          [["Criminal verdicts read", "43,477"],
           ["About public procurement", "1,765"],
           ["  convicted / acquitted / other", "1,157 / 443 / 165"],
           ["Distinct companies named in procurement convictions", "2,004"],
           ["  on the buyer side only (hospitals, councils, utilities)", "1,468"],
           ["  on the supplier side", "536"],
           ["Convictions quoting a Prozorro tender number", "130, covering 292 tenders"]],
          [4.9, 1.6])
    table(doc,
          ["Firms in", "Firms", "Named in a conviction", "Rate"],
          [["any recurring co-bidding pair", "38,691", "366", "0.95%"],
           ["*the 188 shared-owner pairs", "*367", "*4", "*1.09%"],
           ["pairs where AMCU found both firms guilty", "1,368", "23", "1.68%"]],
          [3.0, 1.0, 1.6, 0.9])
    rich(doc, [("Criminal convictions do not concentrate in our pairs. ", True),
               ("4 of 367 firms is the background rate. The criminal route in procurement "
                "mostly convicts officials on the buyer side for embezzlement and "
                "negligence; it does not reach colluding suppliers. One acquittal fact is "
                "worth knowing: 25% of procurement verdicts are acquittals, against 4.6% "
                "across all verdicts I read.", False)])
    callout(doc, "Counted by firm, not by pair.",
            "One convicted firm with 1,948 co-bidding partners flags 1,948 pairs, and the "
            "20 best-connected convicted firms account for 58% of all flagged pairs. A pair "
            "rate would be meaningless here.", AMBER)

    # ------------------------------------------------------------------ NAZK
    h1(doc, "10. What Ukraine records as corruption")
    para(doc,
         "The NAZK register of persons who committed corruption offences has 61,395 records, "
         "from the union of the November 2024 snapshot and the live API. Every record is a "
         "natural person. It carries no EDRPOU, no tax number and no employer.")
    table(doc,
          ["", "Share"],
          [["Late or missing asset declaration", "*44%"],
           ["Administrative code (a fine)", "53.8%"],
           ["Criminal code", "30.0%"],
           ["Mentions public procurement", "*0.06%, 37 records"]],
          [4.0, 2.5])
    para(doc,
         "In Ukrainian official statistics, \"corruption\" is mostly paperwork by officials. "
         "Any write-up has to say which kind of corruption it means. The only possible join "
         "to company owners is on the name string, and against a permutation control that "
         "join is only 1.57x better than chance for court-decision records. It cannot "
         "identify anyone reliably and was not used.")

    # ------------------------------------------------------------------ model
    h1(doc, "11. Forecasting who AMCU sanctions next")
    para(doc, "Built, tested honestly, and a negative result.", italic=True, color=GREY,
         space_after=9)
    para(doc,
         "Behaviour from December 2019 to December 2022 predicts AMCU sanctions issued in "
         "2023 to 2026, so the outcome did not exist when the firms were bidding. Firms "
         "already sanctioned before 2023 were removed. Firms are split 60/20/20 into train, "
         "validation and test with no firm in two splits, which was Peter's point and is "
         "asserted in code. Test set: 3,956 firms, 695 newly sanctioned, base rate 17.6%.")
    table(doc,
          ["Model", "Features", "Firm AUC"],
          [["*Size and activity only", "*5", "*0.758"],
           ["Logistic regression", "27", "0.752"],
           ["Neural network, two layers", "27", "0.751"],
           ["Random forest, 400 trees (best of seven learners)", "27", "0.762"]],
          [3.6, 1.0, 1.0])
    rich(doc, [("Five facts about firm size do as well as everything. ", True),
               ("Seven learners, including two neural networks and gradient boosting, land "
                "within 0.01 of each other. In a size-matched comparison, five of seven "
                "collusion signals point the wrong way: sanctioned firms bid in more "
                "competitive lots and are less often the only two bidders. Bid-submission "
                "timing, rebuilt from BRONZE because GOLD's version is empty, adds nothing "
                "either (AUC 0.678 to 0.680).", False)])
    callout(doc, "What the model really predicts:",
            "who AMCU investigates, not who rigs bids. Large, busy firms with real "
            "competitors meet losing bidders who complain. That is a finding about how "
            "enforcement selects its cases, and it drives recommendation 3.", AMBER)

    # ------------------------------------------------------------- corrections
    doc.add_page_break()
    h1(doc, "12. Claims that did not survive checking")
    para(doc,
         "Nine of these are mine, found and withdrawn. Including them is the point: the "
         "results above are believable because this section exists.")
    table(doc,
          ["Claim", "What checking showed", "Whose"],
          [["6,723 pairs file their bids within ten minutes of each other on every shared "
            "lot", "*Withdrawn. 69% of them share only three lots, where this is cheap. "
            "Requiring ten or more shared lots leaves 38 pairs, and none has both firms "
            "sanctioned.", "Mine"],
           ["The risk model reaches 98% precision in its top 100",
            "*Withdrawn. One prolific firm filled 94 of the 100 places, and 9,667 firms sat "
            "in both train and test. Scored per firm on a clean split: 62% in the top 50, "
            "and k=50 is unstable.", "Mine"],
           ["Matt already has AMCU data in Snowflake",
            "*Withdrawn. FLAG_BIDDER_SANCTIONED_BY_AMCU is NULL in all 28,753,062 GOLD rows. "
            "The rebuilt register is the only copy, now loaded to DEV.", "Mine"],
           ["Prozorro or DASU findings feed AMCU cases",
            "*Not supported. Pre-registered test: 23.70% vs 25.36%, 0.93x, p = 0.281. "
            "Wrong direction. A question for Roman.", "Mine"],
           ["287 firms in the register pass the screen but are unexplained",
            "*Withdrawn. Zero of 1,315 pass the exact screen. My query counted distinct "
            "tenders at any date with no method filter, against 56.8% of the bid records.",
            "Mine"],
           ["34 AMCU decisions were annulled on appeal",
            "*Withdrawn. Jaccard 0.27 against the other classifier; both of us misread "
            "skasovano, which attaches to a court's judgment and not to the AMCU decision. "
            "True range 11 to 41.", "Mine"],
           ["Ownership enrichment is 3.06x in the top decile",
            "*Wrong in both directions. A subset party cap let common names through. Under a "
            "national cap, decile 1 falls 1.91x to 1.15x and the top decile rises 3.06x to "
            "5.49x, or 5.68x among never-sanctioned firms.", "Mine"],
           ["743 duplicate rows need removing from the register",
            "*Withdrawn. The pipeline already keys on body, decision number, date and EDRPOU. "
            "The real residual is 16 of 3,433 groups, 0.47%.", "Mine"],
           ["A refresh adds 745 new in-window register rows",
            "*Withdrawn. A date parser inferred the wrong format and silently dropped 75.6% "
            "of rows. The committed register is unaffected and the true change is zero.",
            "Mine"],
           ["The screened population is 60,993 firms",
            "Reproduced independently from the raw JSON at 60,998, a 0.008% difference.",
            "Pipeline"],
           ["Model M7_cs is a distinct model",
            "It is identical to M3_graphfeat.", "Pipeline"]],
          [1.85, 4.1, 0.65], fontsize=8)

    # ------------------------------------------------------------- negatives
    h1(doc, "13. Negative results")
    para(doc,
         "Each of these closes a line of enquiry, which is worth as much as opening one.")
    bullet(doc, [("Companies do not register shortly before winning. ", True),
                 ("The professor asked directly. At a one-week threshold, 0 of 12 flagged "
                  "firms are sanctioned. At six months the ratio is 1.37 with p = 0.0035, but "
                  "precision is 4.6%, so it is not usable as a flag at any threshold. The "
                  "naive version of this test gives p = 1.8e-10 and is a left-censoring "
                  "artefact.", False)])
    bullet(doc, [("The shadow companies are real. ", True),
                 ("98.82% appear in the state register, and the firms the model scores highest "
                  "are more likely to be registered, not less: 98.09% in decile 1 against "
                  "99.19% in decile 7. Whatever is happening, it is not fictitious entities.",
                  False)])
    bullet(doc, [("There is no price gradient in the risk score. ", True),
                 ("Within the top decile, p = 0.49. Buyer concentration, buyer count and "
                  "single-bidder rate are perfectly rank-correlated with the score, which "
                  "means the score is largely restating market structure.", False)])
    bullet(doc, [("Enforcement intensity moves against detection. ", True),
                 ("DASU violations per monitoring fall from 63.7% to 54.7% while the model's "
                  "signal rises. Rank correlation -1.000 across 8 of 8 models. Per audit "
                  "office the median correlation is -0.095, and only 8 of 45 offices are "
                  "structural.", False)])
    bullet(doc, [("Sanctioned owners do not reincorporate at a higher rate. ", True),
                 ("Within the same person, before and after their own decision, the ratio "
                  "is 0.88x over a two-year window, p = 0.044. The 556 firms with "
                  "post-sanction registrations are a prompt to look, not evidence of "
                  "evasion.", False)])
    bullet(doc, [("Pair-level prediction has a low ceiling. ", True),
                 ("50.7% of positives are reachable at pair level at all, and pair ROC is "
                  "0.573. The single-screen ranking test puts share-within-10-minutes below "
                  "chance on both folds.", False)])
    bullet(doc, [("A bigger model does not help. ", True),
                 ("Neural networks, gradient boosting and random forests all land within "
                  "0.01 AUC of logistic regression, and five size features match all 27. "
                  "The limit is the label, not the learner.", False)])
    bullet(doc, [("Synchronised bid timing is not a collusion signal here. ", True),
                 ("The 38 pairs that always file within ten minutes over ten or more shared "
                  "lots include no pair with both firms sanctioned.", False)])
    bullet(doc, [("Criminal convictions do not mark our pairs. ", True),
                 ("4 of the 367 firms in the 188 pairs, 1.09%, against 0.95% for all "
                  "recurring co-bidders.", False)])
    bullet(doc, [("The corruption register cannot be joined to companies. ", True),
                 ("It has no company identifier, and name matching is only 1.57x better "
                  "than chance.", False)])

    # ------------------------------------------------------------- infra
    h1(doc, "14. Infrastructure everyone on this project needs to know")
    callout(doc, "Read this before writing another warehouse query.",
            "BRONZE_RAW_TENDERS has 28,779,842 rows. 48.3% of them, 13,890,558, store the "
            "payload as a VARCHAR JSON string rather than as an OBJECT. A JSON path "
            "expression against a VARCHAR returns NULL silently, with no error.", RED)
    para(doc,
         "The practical effect: a direct data:bids lookup finds zero bids in the VARCHAR half "
         "of the table and sees 2,039,217 of 3,588,586 bid-bearing tenders, which is 56.8%. "
         "Any query written the obvious way is reading just over half the data and reporting "
         "the result as if it were the whole. This invalidated one of my own earlier findings "
         "before I caught it. Every query should open with a type guard that parses the "
         "VARCHAR half before touching any path.")
    para(doc,
         "Two related traps worth recording. The SILVER schema contains zero tables visible to "
         "our role, so there is no intermediate layer to fall back on. And the source files "
         "are month-partitioned by ingestion month, not by the tender's own date, so partition "
         "pruning by date does not work.")
    rich(doc, [("Twelve of GOLD's 83 engineered signals are empty. ", True),
               ("They are NULL in all 28,753,062 rows, including "
                "FLAG_BIDDER_SANCTIONED_BY_AMCU, SIGNAL_SHORTEST_INITIAL_BID_GAP and "
                "SIGNAL_SUPPLIER_DOCUMENT_METADATA_OVERLAP. Any model that lists them as "
                "features is using nothing.", False)])
    rich(doc, [("The three-way join now lives in Snowflake. ", True),
               ("The owner register, the rebuilt AMCU register and the co-bidding tables are "
                "loaded to PROZORRO.DEV as versioned MC_ tables, with MC_V_ views that "
                "reproduce 188 pairs, 19 both-sanctioned and the 1.21% base rate exactly. "
                "Nothing canonical was changed, and the local files remain as a backup.",
                False)])

    # ------------------------------------------------------------- patterns
    doc.add_page_break()
    h1(doc, "15. Patterns in the evidence")
    para(doc,
         "Roman's suggestion on 29 October was to stop trying to prove that specific people "
         "are corrupt and instead do what Jim Collins did in Good to Great: look across "
         "everything we have learned for the patterns that keep appearing, good and bad, and "
         "turn them into mechanisms. These are the patterns. Each one rests on a result "
         "earlier in this document.")
    h2(doc, "Negative patterns: where the system fails")
    for t, d in [
        ("N1. Competition is faked with sister companies. ",
         "Recurring competitors share an owner 24x more often than the same firms paired "
         "with others. When they do, they are the only two bidders on 60% of their shared "
         "lots against 15.4%, one firm wins every lot in 56.4% of pairs against 35.9%, and "
         "AMCU has found both guilty 8.4x more often. (Sections 1 and 2.)"),
        ("N2. Enforcement follows complaints and size, not collusion. ",
         "Firm size alone predicts AMCU sanctions as well as every behavioural signal "
         "together, and sanctioned firms sit in more competitive lots, not fewer. In a staged "
         "two-bidder lot the losing bidder is the sister company, so nobody complains. A "
         "complaint-driven system is structurally blind to exactly this. (Section 11.)"),
        ("N3. The labels that oversight depends on are disappearing. ",
         "DASU stopped coding its findings in late 2024: 81.1% coded in Q3, 3.4% in Q4, "
         "zero in 2025. Its 2018 dictionary has no code for six of the fourteen kinds of "
         "violation auditors now find, including 546 findings about the EU's Ukraine "
         "Facility. (Sections 3 and 4.)"),
        ("N4. The registers do not connect. ",
         "The corruption register has no company or employer code. AMCU publishes only a "
         "rolling three-year window, with no fines and with the decision texts blocked to "
         "download. GOLD's AMCU flag is empty. There is no trace of DASU findings feeding "
         "AMCU cases. Every join in this project had to be built by hand. (Sections 9, 10 "
         "and 14.)"),
        ("N5. Bid rigging never reaches a criminal court. ",
         "Zero convictions in 17,746 cases. Procurement convictions for related crimes "
         "target buyer-side officials and do not reach colluding suppliers. (Section 9.)"),
    ]:
        bullet(doc, [(t, True), (d, False)])
    h2(doc, "Positive patterns: what already works")
    for t, d in [
        ("P1. When AMCU decides, the decision holds. ",
         "91.3% of appealed decisions are upheld. The weak point is which cases are opened, "
         "not the quality of the decisions. (Section 9.)"),
        ("P2. The information needed is already public. ",
         "98.82% of the companies are real and registered, and 146 of the 188 pairs have "
         "openly related names. Nobody is hiding the link; nobody is checking it. (Sections "
         "1 and 13.)"),
        ("P3. Sanctions do not set off a wave of new shell companies, and cheap methods "
         "work. ",
         "Owners register fewer firms after a sanction (0.88x), so a firm-level check covers "
         "most of the risk. A transparent word-count model matches an LLM and logistic "
         "regression matches neural networks, so the tools below can be cheap, explainable "
         "and defensible in court. (Sections 3, 7 and 11.)"),
    ]:
        bullet(doc, [(t, True), (d, False)])

    # ------------------------------------------------------- recommendations
    doc.add_page_break()
    h1(doc, "16. Seven recommendations for the Ukrainian system")
    para(doc,
         "Each recommendation answers a pattern above, names who would use it, says what "
         "already exists, and says what we have already built. None of them depends on "
         "proving that any individual is corrupt. None of them is a \"corruption score\": "
         "every output is a reason to look more closely, and the final judgement stays with "
         "the buyer, the auditor, the regulator or a court. The first, second, fourth and "
         "sixth can be shown working now. Recommendations 6 and 7 come from the 5 November "
         "meeting and rest on section 17.")
    table(doc,
          ["", "Mechanism", "For", "Answers", "Our status"],
          [["1", "*Related-bidder alert at bid opening", "Buyers, DASU, Dozorro monitors",
            "N1, P2", "*Built offline"],
           ["2", "*Automatic Article 17 check against AMCU's full history",
            "Buyers, Prozorro, AMCU", "N4, P3", "*Data built"],
           ["3", "Proactive screen for quiet markets", "AMCU", "N2, P1", "Partly built"],
           ["4", "*Assistant that restores DASU violation codes, and a new dictionary",
            "DASU, the EU", "N3, P3", "*Built"],
           ["5", "Connect the registers: company codes and a referral trail",
            "AMCU, DASU, NAZK, courts, NABU", "N4, N5", "Policy change"],
           ["6", "*Favouritism indicator for DASU", "DASU", "Section 17", "*Built"],
           ["7", "Visible subcontracting and a confidential report route for small firms",
            "Prozorro, NAZK, AMCU", "Section 17", "Policy change"]],
          [0.3, 2.6, 1.6, 0.8, 1.1], fontsize=8.5)

    def rec(title, rows):
        h2(doc, title)
        for label, text in rows:
            rich(doc, [(label + " ", True), (text, False)], space_after=5)

    rec("Recommendation 1. Warn the buyer when two bidders on the same lot share an owner", [
        ("The problem.",
         "Pattern N1. Sister companies bid against each other to make a single-supplier "
         "purchase look competitive. The ownership information that shows it is already "
         "public in the state register (P2)."),
        ("The mechanism.",
         "When bids on a lot are opened, check every pair of bidders against the state "
         "register for a shared founder, director or beneficial owner. Use the full "
         "three-part name and ignore names carried by more than ten firms nationally, the "
         "rule tested in section 1. Show the result to the buyer's evaluation committee and "
         "log it for DASU and AMCU. Separately, flag pairs that keep meeting: three or more "
         "shared lots. The professor's stronger version, which we now recommend: the match "
         "triggers a review automatically, instead of waiting for a complaint. Run the same "
         "check on the contact details every bid already carries: two bidders on one lot "
         "with the same phone number or email (ignoring contacts used by more than five "
         "bidders, which belong to tender agents and accountants). This also covers sole "
         "traders, who have no founder records."),
        ("Why we think it works.",
         "Of the pairs the ownership rule selects, about 1 in 10 already have both firms "
         "found guilty by AMCU, against 1 in 83 for other recurring pairs. For company "
         "pairs that share a phone or email it is 1 in 5 (20.4% against 1.1%), and it "
         "finds mostly different pairs: only 11 of the 188 ownership pairs share contacts. "
         "AMCU reached those decisions without ever seeing either screen (section 17)."),
        ("What exists today.",
         "DASU already chooses procedures to monitor with automated risk indicators. To my "
         "knowledge none checks shared ownership between bidders on the same lot. This "
         "should be confirmed with DASU or Prozorro."),
        ("What we have built.",
         "The full join of Prozorro bids, the owner register and the AMCU register; the list "
         "of 188 pairs; the views in Snowflake DEV; and the two interactive pages "
         "(cobidding_pairs.html, ownership_network.html). Deployment needs a live register "
         "feed and the Prozorro API, both public."),
        ("Limits.",
         "An alert is not a disqualification: related firms may lawfully both bid, and a "
         "genuine holding group looks the same. It catches the careless cases. 146 of the "
         "188 pairs have openly similar names, and a careful actor would use a nominee. Sole "
         "traders have no founder records. So the alert sets a floor, not a full count."),
        ("For Roman.",
         "Should Ukrainian law require bidders to declare common ownership with other "
         "bidders on the same lot? EU Directive 2014/24/EU, Article 57(4)(d), lets a buyer "
         "exclude a bidder where there are sufficiently plausible indications of agreements "
         "aimed at distorting competition. Is there a Ukrainian equivalent, and would an "
         "alert like this count as such an indication?"),
    ])
    rec("Recommendation 2. Check every bidder automatically against AMCU's full history", [
        ("The problem.",
         "Article 17 already makes an AMCU finding of anti-competitive concerted action in "
         "the previous three years a mandatory ground for refusing a bidder. But the buyer "
         "has to find that finding alone. AMCU publishes only a rolling window, without "
         "fines and without a joinable history, and the warehouse flag meant for this is "
         "empty in every row (N4)."),
        ("The mechanism.",
         "A lookup, offered as an API and inside Prozorro, that returns for any EDRPOU every "
         "AMCU decision and the date its exclusion window ends, and shows it to the buyer at "
         "bid evaluation. As a second step, show firms that share an owner with an excluded "
         "firm as \"check\", not as \"excluded\"."),
        ("Why we think it matters.",
         "With bids now running to April 2026: 221 sanctioned firms won 1,700 lots within "
         "three years after one of their own AMCU decisions (section 17). That is a floor, "
         "because most decisions are from 2024 to 2026 and their windows have only just "
         "opened. Not every such win is a breach, since a firm can show it has "
         "\"self-cleaned\" and simplified purchases do not apply the full grounds, which is "
         "exactly why the buyer needs the lookup to ask the question. Pattern P3 means a "
         "firm-level check covers most of the risk."),
        ("What we have built.",
         "The rebuilt AMCU register, 2018 to 2026: 1,774 decisions, 6,929 firm-decision "
         "rows, 4,859 firms each labelled with outcome, appeal result and exclusion-window "
         "end date. It is loaded to Snowflake DEV."),
        ("What AMCU should fix.",
         "Publish the full history instead of a rolling window, with the EDRPOU, the fine, "
         "the appeal outcome and the decision text in machine-readable form."),
    ])
    rec("Recommendation 3. Give AMCU a proactive screen for the quiet markets", [
        ("The problem.",
         "Pattern N2. AMCU's cases come where there are real competitors to complain. A "
         "staged lot has no real loser, so it produces no complaint."),
        ("The mechanism.",
         "A monthly list, for each AMCU regional office, of buyers and markets where the "
         "staged-competition shape keeps repeating: lots with exactly two bidders, one firm "
         "always winning, and a shared owner. Rank within size bands so the list is not just "
         "the largest firms. Do not use a model trained on past AMCU decisions to build this "
         "list: section 11 shows that it would repeat the existing bias."),
        ("How to know it works.",
         "AMCU investigates some cases from the list and an equal number chosen at random, "
         "and compares how often each finds a violation. That is the only fair test, and it "
         "would give Ukraine its first unbiased measure of how common bid rigging is."),
        ("Where to start.",
         "Zhytomyr region. It has 15.4% of the lots where both firms of a shared-owner pair "
         "bid, against 3.6% of all lots, 4.3 times its normal weight (section 17)."),
        ("What we have built.",
         "The pair screen, the per-lot win and two-bidder statistics, the size-matched "
         "design, the pair view, and the buyer-level counts in section 17. The monthly feed "
         "is not built yet."),
    ])
    rec("Recommendation 4. Restore DASU's violation codes and update the dictionary", [
        ("The problem.",
         "Pattern N3. Since late 2024 DASU findings carry no code, so nobody can count what "
         "auditors find. The 2018 dictionary cannot describe six of the fourteen kinds of "
         "violation found today."),
        ("The mechanism.",
         "(a) An assistant inside the auditor's workflow that reads the conclusion as it is "
         "written and suggests codes, which the auditor confirms or changes. Labels come "
         "back at almost no cost, and the auditor keeps the decision. (b) Back-fill the "
         "10,736 conclusions written without codes. (c) Add codes for the categories the "
         "2018 dictionary lacks: discrepancy notice not issued, construction price build-up, "
         "construction contract terms, Ukraine Facility conditions, localisation "
         "requirement, expected-value justification and electronic signature."),
        ("Why we think it works.",
         "0.836 micro F1 on later documents it never saw; 87.1% of uncoded conclusions "
         "receive a code; an LLM did no better (P3). The model is a word-count classifier, "
         "so any suggestion can be explained by the words that produced it."),
        ("Who else benefits.",
         "The EU. 546 findings about Ukraine Facility conditions are invisible in today's "
         "statistics because no code exists for them."),
        ("Limits.",
         "Weak on rare violation types (macro F1 0.648), which is why the auditor must "
         "confirm. No classifier can be more consistent than the labels it learned from."),
    ])
    rec("Recommendation 5. Connect the registers with company codes and a referral trail", [
        ("The problem.",
         "Patterns N4 and N5. A case can start at DASU, go to AMCU, reach a court and end in "
         "the NAZK register, and no common key follows it. We had to match companies by "
         "searching verdict texts and match people by name."),
        ("The mechanism.",
         "Four changes, all about organisations, not private persons: (a) NAZK records the "
         "EDRPOU of the offender's employing body; (b) AMCU decisions carry the Prozorro "
         "tender numbers and the EDRPOU of every firm; (c) the court register keeps "
         "individuals redacted but puts company codes and Prozorro tender numbers in "
         "structured fields, since today they appear only in the text (we found 292 tender "
         "numbers in 130 convictions); (d) a recorded referral when DASU finds signs of "
         "collusion and sends them to AMCU, and when AMCU finds signs of official "
         "involvement and sends them to NABU or a prosecutor, with the outcome tracked."),
        ("Why it matters.",
         "Today there is no evidence that DASU findings feed AMCU (0.93x, p = 0.28), and "
         "bid rigging never reaches criminal court. Without a referral trail, nobody can "
         "tell whether that is a gap in the law or a gap in practice."),
        ("For Roman.",
         "Is there a formal referral duty between DASU, AMCU and NABU today, and could "
         "AMCU findings with signs of official involvement be referred as abuse of office?"),
    ])
    rec("Recommendation 6. Give DASU a favouritism indicator", [
        ("The problem.",
         "The professor's point: an official who picks the same company again and again, "
         "more than you would expect. A raw share (\"40% of this buyer's contracts go to "
         "one firm\") is unfair to small markets with only one real supplier, and the data "
         "confirms it: concentration mostly tracks how few firms bid at the buyer "
         "(section 17)."),
        ("The mechanism.",
         "Flag a buyer-supplier relationship when the supplier wins at least twice as "
         "often at this buyer as it does at every other buyer, after adjusting for how "
         "many bidders each lot had. Feed the flag into DASU's risk indicators."),
        ("Why we think it works.",
         "At the same buyers, when DASU audited a tender won by a flagged supplier and "
         "recorded violation codes, it found a violation in choosing the winner in 54.6% "
         "of cases, against 37.6% for other winners: 1.45 times as often (section 17). The "
         "flag does not line up with AMCU bid-rigging decisions, which fits: favouritism is "
         "the buyer's behaviour, and DASU, not AMCU, audits buyers."),
        ("What we have built.",
         "The indicator itself: 371 flagged relationships at 291 buyers, from 39,582 "
         "relationships with enough bids to judge. It works at the level of the buyer "
         "organisation, and now also at the officer level: the contact person Prozorro "
         "publishes on every tender. 161 officer-supplier relationships at 137 officers are "
         "favoured, 43% of them invisible at buyer level; when DASU audits a tender an "
         "officer gave the favoured supplier, a bid that should have been rejected was not "
         "in 54.5% of cases vs 41.7% (p = 0.01). The flag names the officer, as a pattern "
         "to review, not a finding of wrongdoing."),
        ("Limits.",
         "A flagged relationship can be legitimate: a framework agreement, or the only "
         "local supplier of a specialist product. The flag is a reason to audit."),
    ])
    rec("Recommendation 7. Make subcontracting visible, and give small firms a safe way to "
        "report a middleman", [
        ("The problem.",
         "Peter's point from 5 November: a large firm wins and passes the work to a small "
         "firm that bid against it, taking a cut for nothing. The OECD lists \"the winning "
         "bidder subcontracts work to unsuccessful bidders\" as a bid-rigging warning sign, "
         "because it is how a losing cover bidder gets paid."),
        ("What the data can see today.",
         "Only what bidders declare. 1.4% of winning bids declare a planned subcontractor, "
         "70% of those declarations name no one specific, and 62 lots have a winner naming "
         "a rival from the same lot. Sole traders are a quarter of all bids but, as people, "
         "are named by surname and initials or a personal tax number, so they slip past a "
         "company-code check: only 4 lots have a winner naming a sole-trader rival, and the "
         "codes in all declarations show 436 chains (a winner names S, and S names a third "
         "party on its own wins). Subcontracts made after the award are not in Prozorro "
         "at all, so the middleman pattern cannot be measured with public data."),
        ("The mechanism.",
         "(a) Bidders name every planned subcontractor with its identifier: the EDRPOU for "
         "a company, the personal tax number (РНОКПП) for a sole trader, not \"will be "
         "engaged\" or a surname. (b) Actual subcontracts and payments are recorded in the Prozorro "
         "contract record after the award. (c) An automatic flag when a winner pays a firm "
         "that bid against it on the same lot, or a firm or sole trader that shares its "
         "phone, email or owner, or that passes the work on again. (d) For small firms, a \"middleman\" report "
         "type in the channels that already exist, tied to the Prozorro tender number: "
         "NAZK's anonymous whistleblower portal (since September 2023) and AMCU's leniency "
         "programme, which allows anonymous preliminary consultations."),
        ("For Roman.",
         "Can Prozorro legally require post-award subcontract reporting, and does the "
         "whistleblower law protect a company, or only a person, that reports?"),
    ])
    callout(doc, "What we do not recommend.",
            "Publishing lists of company names as \"corrupt\". A shared owner is a register "
            "entry, and an AMCU decision is a competition finding, not a conviction. The "
            "lists are for investigators to check, not for publication.", AMBER)

    # ------------------------------------------------------------- 5 November
    doc.add_page_break()
    h1(doc, "17. Buyers, favouritism and subcontracting (5 November meeting)")
    para(doc, "New findings. Every question from the meeting, answered.", italic=True,
         color=GREY, space_after=9)
    para(doc,
         "One new warehouse table holds every bid with its buyer: 5,467,933 bids on "
         "2,430,896 tenders from 31,832 buyers, January 2020 to April 2026. The unit is the "
         "buyer organisation; the officer-level results, using the contact officer Prozorro "
         "publishes on each tender, are at the end of this section.")
    callout(doc, "A data trap, caught.",
            "Under martial law Prozorro hides sensitive tenders by overwriting names and "
            "codes with zeros: 43,497 pre-invasion tenders (4.6%) and 451 since. Zeros match "
            "zeros, so before this was caught, \"winner names a rival as subcontractor\" "
            "read 789 lots; after, 62. All results below exclude masked tenders, which are "
            "one more part of the system we cannot see.", AMBER)

    h2(doc, "Which buyers award to the 188 pairs")
    table(doc,
          ["", "2020 to 2022", "2023 onwards"],
          [["Buyers that awarded a lot to a pair firm", "2,893", "1,977"],
           ["Lots awarded to pair firms", "10,203", "8,159"],
           ["*Lots where both firms of a pair bid", "*1,697", "*30"],
           ["  and one of the two won", "1,074 (63%)", "15"]],
          [3.4, 1.5, 1.5])
    bullet(doc, [("Spread out, not a few buyers. ", True),
                 ("The top 10 buyers hold only 10% of the lots where a pair bid together. "
                  "The median lot won by a pair firm is 114,000 UAH.", False)])
    bullet(doc, [("Concentrated by region. ", True),
                 ("Zhytomyr region has 15.4% of those lots against 3.6% of all lots, 4.3 "
                  "times its normal weight. Donetsk is 2.0 times, Dnipropetrovsk 1.4. Lviv, "
                  "Poltava, Mykolaiv and Vinnytsia are well below their weight.", False)])
    bullet(doc, [("For some small buyers it is most of their business. ", True),
                 ("A Zhytomyr district property department (12 of its 16 lots), Bronyky "
                  "village council (12 of 20), Horodnia city council in Chernihiv region "
                  "(11 of 14), a state penitentiary enterprise in Kirovohrad region (7 of "
                  "7).", False)])
    bullet(doc, [("After 2022 the pairs almost stopped bidding together, ", True),
                 ("from 1,697 lots to 30, while their firms kept winning alone. Part of "
                  "this is selection, because the pairs were found in 2020 to 2022 data. "
                  "AMCU decisions and wartime rules are other possible causes; not "
                  "tested.", False)])

    h2(doc, "Does a buyer favour a supplier beyond what you would expect?")
    para(doc,
         "The baseline is the supplier itself at every other buyer, adjusted for how many "
         "bidders each lot had, so a firm that wins one lot in two everywhere is not "
         "favoured for winning one in two here. A relationship is \"favoured\" at twice its "
         "expected wins, with a false-discovery rate under 1%.")
    table(doc,
          ["", "Result"],
          [["Relationships with 10+ competitive bids here and elsewhere", "39,582"],
           ["*Favoured", "*371 (0.9%), at 291 buyers"],
           ["Favoured, firms AMCU found guilty vs others", "0.9% vs 0.9%, p = 0.71"],
           ["Tenders won by the favoured supplier: audited by DASU",
            "*6.31% vs 4.14% for other winners, p = 3e-15"],
           ["When audited with codes: a violation in choosing the winner",
            "*54.6% vs 37.6%, 1.45x, p = 2e-7"]],
          [3.7, 2.8])
    rich(doc, [("Favouritism lines up with DASU, not with AMCU, and that fits. ", True),
               ("Favouritism is the buyer's behaviour, and DASU audits buyers, while AMCU "
                "judges bidders. The audit rate may be partly mechanical, because DASU's risk "
                "indicators can flag repeat winners. The stronger evidence is what DASU finds "
                "once it looks. The largest favouring buyers include three Kyiv district "
                "education departments, two nuclear power plants, Ukrposhta and a National "
                "Guard supply base. A favoured relationship can be legitimate, for example "
                "a framework agreement or the only local supplier.", False)])

    h2(doc, "How spread out is each buyer's business?")
    para(doc,
         "The professor's picture: take a buyer's contracts and count how many different "
         "firms got them, from every contract to a different firm through to every "
         "contract to one firm. Buyers with 20 or more awarded lots that had at least two "
         "bidders, so the buyer had a choice (buyer_spread.py).")
    table(doc,
          ["Contested lots", "Pre-war", "Wartime", "All years"],
          [["Buyers", "5,463", "6,774", "10,096"],
           ["Median share of the top supplier", "12.9%", "11.9%", "*11.5%"],
           ["Buyers whose top supplier has half or more", "100", "58", "*81 (0.8%)"],
           ["  three quarters or more", "9", "3", "5"],
           ["Different winners per 100 lots (median)", "62.5", "62.3", "61.5"]],
          [3.2, 1.1, 1.1, 1.1])
    bullet(doc, [("Most buyers spread their business. ", True),
                 ("At the typical buyer the biggest supplier wins about one contested lot "
                  "in nine. Counting single-bidder lots too, 297 of 13,796 buyers give half "
                  "or more to one firm, because a lot nobody else bid on is not a choice.",
                  False)])
    bullet(doc, [("Concentration is mostly small markets. ", True),
                 ("Where only 6 to 20 firms ever bid, the top supplier's median share is "
                  "36.8%; where over 100 bid, 8.3% (rank correlation -0.67). Matt's point "
                  "holds.", False)])
    bullet(doc, [("Concentrated is not the same as favoured. ", True),
                 ("The favouritism test flags the top supplier at only 11 of the 73 "
                  "concentrated buyers where it can be tested, and 279 of the 290 buyers "
                  "with a favoured supplier look spread out in this picture. The plain "
                  "count mostly finds small markets; the test against the supplier's record "
                  "elsewhere is what finds favouritism. That is why recommendation 6 uses "
                  "the test.", False)])
    bullet(doc, [("DASU agrees at every level. ", True),
                 ("When DASU audits a contested tender and records codes, a tender won by "
                  "the buyer's biggest supplier more often carries \"a bid that should have "
                  "been rejected was not\" (corruptionAwarded): 45.9% vs 39.0% at buyers "
                  "that spread their business, 51.5% vs 44.8% in the middle, 56.5% vs 47.6% "
                  "at concentrated buyers (88 audits, not significant alone). Pooled, odds "
                  "ratio 1.32, p = 3e-9.", False)])

    h2(doc, "Cheapest or familiar?")
    table(doc,
          ["Win rate", "Newcomer", "1-2 earlier wins", "3-9", "10+"],
          [["Lowest price, pre-war", "*68.6%", "92.7%", "95.5%", "94.8%"],
           ["Lowest price, wartime", "*66.8%", "84.5%", "86.5%", "89.9%"],
           ["Not lowest, pre-war", "7.7%", "20.8%", "20.2%", "14.3%"],
           ["Not lowest, wartime", "12.2%", "19.2%", "19.5%", "16.4%"]],
          [2.0, 1.1, 1.3, 0.9, 0.9])
    bullet(doc, [("Price decides most awards. ", True),
                 ("A winner model trained before the invasion and tested on wartime lots: "
                  "price position alone AUC 0.795, track record alone 0.565, both with size "
                  "and crowding 0.841.", False)])
    bullet(doc, [("But the cheapest newcomer loses about one time in three, ", True),
                 ("against 5 to 7% for the cheapest firm the buyer already knows. This "
                  "matches a teammate's 35% vs 14% outsider figure. It is not proof of "
                  "corruption: newcomers more often fail on paperwork, and officials prefer "
                  "firms they know. It is a cost to competition either way.", False)])
    bullet(doc, [("In wartime price matters a little less: ", True),
                 ("the cheapest known firm wins less often (95% to 87%), and a newcomer "
                  "that is not the cheapest wins more often (7.7% to 12.2%). This is the "
                  "pre-war against wartime comparison Roman's meeting asked for.", False)])

    h2(doc, "Does the winner name a losing bidder as its subcontractor?")
    para(doc,
         "Prozorro has the field: each bid declares its planned subcontractors in free "
         "text. 1.4% of the 1,178,112 winning bids on contested lots declare one (1.8% "
         "before the war, 1.1% during), and in a sample 70% of declarations name no one "
         "specific. Only 62 lots have a winner naming a rival from the same lot (15 by "
         "company code), and none among the 1,089 lots a pair firm won against its "
         "partner. Subcontracts after the award are not recorded at all, so the middleman "
         "pattern cannot be measured with public data. That gap is recommendation 7.")

    h2(doc, "Sole traders, shared contacts and subcontract chains (6 November)")
    para(doc,
         "Sole traders (ФОП) bid under a 10-digit personal tax number, so they were "
         "invisible to the company-code checks. They are a quarter of all bidding: 56,307 "
         "sole traders made 1,417,116 bids and won 570,970 lots. Three public sources link "
         "them: the contact details on every bid (a phone on 99.7% of bid records, an "
         "email on 99.99%), the state register of sole traders (29,254 matched to exactly "
         "one record by full name) and the company owner register (sole_traders.py).")
    table(doc,
          ["Firm pairs that met on 3+ lots", "Share a phone or email", "Both found guilty by AMCU"],
          [["Company and company", "142", "*20.4% vs 1.1%, p = 3e-28"],
           ["Company and sole trader", "158", "*13.3% vs 0.6%, p = 5e-21"],
           ["Sole trader and sole trader", "211", "*9.5% vs 0.8%, p = 9e-16"]],
          [2.4, 1.6, 2.5])
    bullet(doc, [("Shared contacts are the strongest screen so far. ", True),
                 ("Twice the AMCU rate of the ownership screen, and mostly different "
                  "pairs: only 11 of the 188 ownership pairs share contacts. Among linked "
                  "company pairs one firm always wins in 53.3%, against 29.2%. Contacts "
                  "used by more than five bidders, which belong to tender agents and "
                  "accountants, are ignored.", False)])
    bullet(doc, [("Sole traders tied to a rival company. ", True),
                 ("In 402 pairs a sole trader bid against a company it founded or runs "
                  "(1,528 lots), and in 49 pairs the sole trader is the contact person on the "
                  "rival company's bid (298 lots).", False)])
    bullet(doc, [("Subcontracting to sole traders, as declared, is rare. ", True),
                 ("4 lots have a winner naming a sole-trader rival. Across all declarations "
                  "that give a valid code, 1,700 winner-to-subcontractor links include 136 sole "
                  "traders, 436 chains where the subcontractor names a third party on its "
                  "own wins, and 11 reciprocal pairs (each names the other).", False)])
    bullet(doc, [("A lead, not a finding: ", True),
                 ("650 lots won by 62 sole traders more than 30 days after their register "
                  "record shows termination. The median gap is over four years, which "
                  "suggests name mismatches; each needs checking before it means anything.",
                  False)])

    h2(doc, "The officer, not just the buyer (7 November)")
    para(doc,
         "Prozorro publishes a contact person on every tender, usually the authorized "
         "procurement officer. On 1,194,916 tenders (50.1%) it is a named person: 37,564 "
         "officers. The favouritism test was rerun with the officer in place of the buyer "
         "(officer_favouritism.py). Officers are named in the review list "
         "(officer_favoured.csv) as patterns to check, never as findings of wrongdoing.")
    table(doc,
          ["", "Result"],
          [["Officer-supplier relationships with 10+ bids to judge", "13,840"],
           ["*Favoured", "*161 (1.2%), 137 officers; 70 not seen at buyer level"],
           ["DASU: a bid that should have been rejected was not",
            "*54.5% vs 41.7% for the same officers' other tenders, p = 0.01"],
           ["Firms AMCU found guilty among favoured", "0.5% vs 1.2%, p = 0.02"],
           ["Officer moves to a new buyer (same name and phone): suppliers that follow",
            "*17.7% of the officer's suppliers vs 12.5% of the old buyer's others, p = 3e-4"]],
          [3.6, 2.9])
    bullet(doc, [("The professor's question, answered at the right level. ", True),
                 ("Favouritism shows up per officer and lines up with DASU findings, as at "
                  "buyer level, and almost half of it was hidden inside large buyers with "
                  "several officers.", False)])
    bullet(doc, [("Suppliers follow officers. ", True),
                 ("Where the same person clearly moved (same name and same phone at both "
                  "buyers, 176 officers), the suppliers they used start winning at the new "
                  "buyer 1.4 times as often as the old buyer's other suppliers. Matched on "
                  "name alone the effect reverses (6.9% vs 10.6%), because namesakes are "
                  "different people; the phone-confirmed test is the valid one. 276 cases "
                  "are listed for review.", False)])

    h2(doc, "Naming the convicted, lawfully (7 November)")
    para(doc,
         "Court verdicts hide personal names by law, but NAZK's register of corruption "
         "offenders publishes each convicted person's name with the court case number. "
         "Joined on case number (court_names.py), 12,723 of the 43,477 verdicts get a "
         "named person; of the 1,157 procurement convictions, 288 (24.9%). Of the 393 people "
         "named in procurement verdicts, 12 share a full name with a Prozorro contact officer "
         "and 238 with a company founder or director (65 of a company that bid). Name "
         "matches need checking person by person. Nobody the register does not name, such "
         "as victims, witnesses or the acquitted, is identified.")

    h2(doc, "Sanctioned firms winning inside their exclusion window")
    para(doc,
         "221 firms AMCU found guilty won 1,700 lots within three years after one of their "
         "own decisions. Most decisions are from 2024 to 2026, so this is a floor. Not "
         "every such win is a breach (a firm can show it has \"self-cleaned\", and "
         "simplified purchases do not apply the full grounds), so it is a list to check, "
         "and the reason for recommendation 2.")

    # ------------------------------------------------------------- 10 November
    doc.add_page_break()
    h1(doc, "18. Sanctions, war-critical industries, look-into-it rules, and a company score")
    para(doc, "New findings from the 10 November meeting notes. Research tables only; masked tenders "
              "excluded. Write-up C19.", italic=True, color=GREY, space_after=9)

    h2(doc, "Does an AMCU sanction change a firm's chance of winning?")
    table(doc,
          ["Bidder's status on the day of the bid", "Bids", "Wins when cheapest"],
          [["Never sanctioned", "915,148", "74.7%"],
           ["A firm later sanctioned, before its decision", "65,237", "71.6%"],
           ["*Within 3 years after a decision", "*753", "*47.3%"],
           ["More than 3 years after", "4,068", "62.9%"]],
          [3.6, 1.2, 1.6])
    bullet(doc, [("A sanction costs a firm wins. ", True),
                 ("With price, crowding, firm size and period held fixed, the odds of winning inside the "
                  "three-year window are 0.76 times those of a never-sanctioned firm. Buyers do reject some "
                  "of these firms.", False)])
    bullet(doc, [("Most sanctioned firms leave Prozorro. ", True),
                 ("Of 797 firms first sanctioned from 2021 to April 2025, 29% still bid the year after and "
                  "17% still won; their wins fell by 94%.", False)])
    bullet(doc, [("Some come back under a new company code. ", True),
                 ("A successor is a firm new to Prozorro and linked by the same founder or director, phone "
                  "or email, or name. 14.2% of sanctioned firms have one, and successors win back about a "
                  "fifth of the lost business (wins recover to 23.5% instead of 5.6%). Among firms that "
                  "stopped bidding, sanctioned ones have a successor 19.3% of the time against 8.2% for "
                  "others (2.4x, p = 2e-12; 19.3% vs 9.0% within size bands). The Article 17 check should "
                  "therefore cover founders, directors and contacts, not only the company code.", False)])

    h2(doc, "War-critical industries")
    table(doc,
          ["Wartime industry", "Linked-bidder lots", "Exclusion-window wins"],
          [["*Clothing, kit and supplies", "*3.4x the all-industry rate", "1.6x"],
           ["Food and agriculture", "2.2x", "1.1x"],
           ["Medical", "1.2x", "2.0x"],
           ["*Defence and security", "0.3x", "*2.6x"]],
          [2.6, 2.1, 1.8])
    bullet(doc, [("Single-bidder awards rose from 36.7% of awarded lots before the war to 51.0% in "
                  "wartime. ", False),
                 ("Results are for what is visible: ", True),
                 ("sensitive wartime defence purchases are not published, so that gap cannot be "
                  "measured.", False)])

    h2(doc, "Where to draw the line: calibrated look-into-it rules")
    table(doc,
          ["Rule (pairs that met on 3+ lots)", "Pairs", "Both sanctioned", "Against the 1.21% base"],
          [["Met on 20+ lots", "12,170", "2.1%", "1.7x"],
           ["Alone together on 40%+ of shared lots", "26,883", "1.8%", "1.5x"],
           ["*A shared owner, phone or email", "*492", "*10.4%", "*8.6x"],
           ["*Met on 10+ lots and a shared owner, phone or email", "*105", "*12.4%", "*10.3x"]],
          [3.2, 0.8, 1.2, 1.3])
    bullet(doc, [("The shape of the dots alone is weak; the tie is what matters. ", True),
                 ("Tiers: investigate first, 10+ lots with a tie; investigate, any tie; watch, 10+ lots "
                  "alone together on 40%+ of them (5,706 pairs, 2.5x).", False)])

    h2(doc, "How unusual is a company? A review-priority score")
    para(doc,
         "Not a probability of corruption. Tested forward: signals from bids before 2023, outcome a first "
         "AMCU decision from 2023 on, 46,562 firms. The first version, which also used winning far above "
         "par and the share of wins with no rival, failed: AUC 0.558, below firm size alone (0.634). The "
         "ties work. With one or more ties (shared owner, shared phone or email, quiet pair), 7.12% were "
         "later sanctioned against 2.77% (2.6x); with two or more, 13.21% (3.9x); within firms of the same "
         "size, 6.54% against 3.04%. It is a flag, not a ranking, and it was chosen after the first version "
         "failed, so a clean check needs decisions from 2027.")

    # ------------------------------------------------------------- model performance
    doc.add_page_break()
    h1(doc, "19. How well the models work, and the tools built on them")
    para(doc, "Every model and rule scored the same way, on data it did not see. Full detail: "
              "Methods_and_Model_Performance.docx and write-up C20; on the dashboard, tab 9.",
         italic=True, color=GREY, space_after=9)
    h2(doc, "What kinds of model these are")
    table(doc,
          ["Family", "What it is", "Used for"],
          [["*Logistic regression", "A generalised linear model, binomial family, logit link; penalised "
            "maximum likelihood", "DASU violation codes; who AMCU sanctions next; who wins a lot"],
           ["*Poisson test", "Wins against those expected from the supplier's record elsewhere; "
            "Benjamini-Hochberg false-discovery control", "favoured suppliers of buyers and officers"],
           ["*Rules", "Fixed conditions, nothing fitted", "review tiers; company review flag"],
           ["Compared, not used", "Random forest, gradient-boosted trees, neural networks", "tested on the AMCU "
            "forecast; none beat logistic regression"]],
          [1.5, 3.2, 2.0])
    h2(doc, "The diagnostics")
    table(doc,
          ["Model or rule", "ROC AUC", "Precision", "Recall (TPR)", "F1", "False positive rate"],
          [["*DASU violation codes, full model", "*0.987", "82.1%", "85.6%", "*0.838", "1.6%"],
           ["DASU codes, dashboard version", "0.984", "77.7%", "86.5%", "0.819", "2.4%"],
           ["Who wins a lot (price, track record, size, crowding)", "0.841", "73.0%", "73.2%", "0.731", "14.3%"],
           ["Who AMCU sanctions next (top 10% of firms)", "0.752", "48.5%", "27.6%", "0.352", "6.3%"],
           ["Company review flag (1+ ties)", "0.590", "7.1%", "33.9%", "0.118", "16.0%"],
           ["Rule: shared owner, phone or email", "-", "10.4%", "2.8%", "0.044", "0.3%"],
           ["Rule: 10+ shared lots and a tie", "-", "12.4%", "0.7%", "0.013", "0.06%"],
           ["Favoured supplier at a buyer (against DASU)", "-", "54.6%", "12.0%", "0.197", "6.4%"],
           ["Favoured supplier of an officer (against DASU)", "-", "54.5%", "17.6%", "0.266", "11.3%"],
           ["Winner model as a surprise-award detector (against DASU unlawful rejection, chance under 10%)",
            "0.769", "9.3%", "19.8%", "0.126", "7.2%"],
           ["*Rule: the cheapest bid lost (same label)", "0.756", "7.1%", "*99.0%", "0.133", "47.8%"]],
          [2.9, 0.7, 0.8, 0.9, 0.6, 0.9])
    bullet(doc, [("The DASU code model is strong; ", True),
                 ("it is the only one that could fairly be called accurate.", False)])
    bullet(doc, [("The AMCU forecast mostly ranks firms by size. ", True),
                 ("Five size features alone reach AUC 0.758. Logistic regression, random forest (0.762), gradient "
                  "boosting and two neural networks all land within 0.01 of each other: the limit is the label "
                  "(who AMCU investigates), not the algorithm.", False)])
    bullet(doc, [("The rules and flags are high precision for a rare event and low recall by design: ", True),
                 ("they say where to look first, not how much collusion there is.", False)])
    bullet(doc, [("Two honest notes. ", True),
                 ("The review flag's tie-only version was chosen after a first version failed the same test, so its "
                  "numbers are optimistic. A leak was found in the AMCU forecast's saved scores (pairs straddling two "
                  "splits labelled as test, inflating AUC to 0.792); it is fixed, and 0.752 is the true figure.", False)])
    bullet(doc, [("A third: the winner model failed as a detector. ", True),
                 ("Turned into a 'surprise award' flag (the winner had a low predicted chance), it did not find "
                  "DASU's award findings as first specified (AUC 0.467). The plain rule 'the cheapest bid lost' "
                  "carries all of the signal for unlawful rejection: 99% of those findings had it, 2.0x the base "
                  "rate, and within those lots neither the model (0.525) nor the amount at stake (0.468) ranks "
                  "further. The two DASU award findings are mirror images: when the cheapest bid loses, the risk "
                  "is an unlawful rejection; when it wins, that it should have been rejected (31.0% vs 20.7%). "
                  "Write-up C21.", False)])

    h2(doc, "From models to tools")
    para(doc, "Which models became dashboard tools, and why the others did not.", space_after=6)
    table(doc,
          ["Tool", "Built on", "Why it is useful"],
          [["*Batch DASU coding (tab 4)", "DASU code model (logistic regression; precision 77.7%, recall 86.5%)",
            "Codes every conclusion DASU has left uncoded since the end of 2024 (9,726 of 10,736 get a code), or "
            "any uploaded file, with a CSV download. Restores the statistics DASU stopped producing."],
           ["*Tender X-ray (tab 10)", "Every rule and test in the console",
            "One tender id, eight checks, each with its own validation number on screen. The question an "
            "auditor actually starts from is 'what is wrong with this tender?'"],
           ["*Cheapest-bid-lost queue (tab 10)", "The rule that beat the winner model",
            "Lots where the cheapest bid lost, ranked by the amount at stake, with an adjustable "
            "'any dot bigger than this' line. Catches 99% of DASU's unlawful-rejection findings."],
           ["Favouritism, review priority, tiers (tabs 3, 6, 8)", "Poisson test; rules", "Already on the dashboard"],
           ["Not built: AMCU forecast", "Logistic regression, AUC 0.752",
            "Mostly ranks firms by size (size alone 0.758); its useful part, the ties, is in the review flag"],
           ["Not built: random forest, boosting, neural networks", "C12 comparison",
            "None beat logistic regression; harder to explain; new infrastructure"]],
          [1.7, 2.0, 3.0], fontsize=8.5)

    # ------------------------------------------------------------- open
    doc.add_page_break()
    h1(doc, "What is still open")
    table(doc,
          ["Item", "Blocked on", "What it needs"],
          [["Roman's legal questions under recommendations 1, 5 and 7", "Roman",
            "Disclosure of common ownership, the Article 57(4)(d) equivalent, referral "
            "duties between DASU, AMCU and NABU, post-award subcontract reporting, and "
            "whether whistleblower protection covers a reporting company."],
           ["Why the pairs stopped bidding together after 2022", "Nobody, mine to do",
            "Separate selection from real change: find pairs the same way in 2023 to 2026 "
            "data and compare."],
           ["Checking the 1,700 exclusion-window wins", "Procedure details",
            "Which were open procedures where Article 17 applied in full, and whether the "
            "firm submitted self-cleaning evidence."],
           ["Check with DASU or Prozorro whether any risk indicator already checks shared "
            "ownership", "Roman or a contact", "One conversation."],
           ["Anna's typology of corruption mechanisms",
            "Anna or Matt",
            "It is cited as 25 mechanisms in 6 categories and is defined nowhere in the repo."],
           ["The R7 retrain and F2 reproduction", "Matt",
            "The firm feature parquet files and the F2 score files."],
           ["The 45 pairs the hand review surfaced", "Nobody, this is mine to do",
            "Each needs its specific lots pulled from Prozorro to see the bidding "
            "sequence, not just the totals."]],
          [1.9, 1.5, 3.2], fontsize=8.5)

    h2(doc, "Two things I would flag as risks rather than tasks")
    bullet(doc, [("Defense cohorts are a selected sample. ", True),
                 ("Ukraine redacts some contracting during the war and the most corrupt "
                  "spending is disproportionately the unpublished part. Every defense result "
                  "has to be stated as conditional or the gap has to be quantified.", False)])
    bullet(doc, [("The register's own consistency is a ceiling. ", True),
                 ("In the validation run both the statistical model and the LLM independently "
                  "assigned a code whose own distinctive terms describe the conduct exactly, "
                  "and DASU had recorded something else. No classifier can score above the "
                  "consistency of the labels it is graded against.", False)])

    doc.add_paragraph()
    para(doc,
         "Scripts, result files and the full write-ups C1 to C15 are in the "
         "prozorro-research-master repository under cartel-screening-audit/. Every figure "
         "in this document is reproducible from them.",
         size=9, color=GREY)

    OUT.parent.mkdir(parents=True, exist_ok=True)
    doc.save(OUT)
    plainify(OUT)   # black Times New Roman, no shading
    print(f"wrote {OUT}")


if __name__ == "__main__":
    build()
