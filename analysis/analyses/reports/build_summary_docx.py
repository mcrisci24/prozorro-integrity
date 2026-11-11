# © 2026 Mark Crisci. All rights reserved. Proprietary and confidential; see LICENSE.
"""Render the cartel-screening work summary as a Word document, in Mark's voice.

Source of the numbers: docs/cartel/C1-C4 and FINDINGS_SUMMARY.md. This script only formats;
every figure in it is reproducible from the scripts under data/.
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
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor

OUT = DELIV / "Cartel_Screening_Audit_Mark_Crisci.docx"

INK = RGBColor(0x00, 0x00, 0x00)
GREY = RGBColor(0x00, 0x00, 0x00)
RULE = RGBColor(0x00, 0x00, 0x00)


def shade(cell, hexcolor: str) -> None:
    return  # plain documents: no cell shading
    el = OxmlElement("w:shd")
    el.set(qn("w:val"), "clear")
    el.set(qn("w:fill"), hexcolor)
    cell._tc.get_or_add_tcPr().append(el)


def setup(doc: Document) -> None:
    s = doc.sections[0]
    s.page_width, s.page_height = Inches(8.5), Inches(11)
    s.left_margin = s.right_margin = Inches(1.0)
    s.top_margin = s.bottom_margin = Inches(0.9)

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
         color=None, space_after=None, align=None):
    p = doc.add_paragraph(style=style)
    if align is not None:
        p.alignment = align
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


def rich(doc, parts, style=None, space_after=None):
    """parts: list of (text, bold) tuples."""
    p = doc.add_paragraph(style=style)
    for text, bold in parts:
        r = p.add_run(text)
        r.bold = bold
    if space_after is not None:
        p.paragraph_format.space_after = Pt(space_after)
    return p


def bullet(doc, parts):
    if isinstance(parts, str):
        parts = [(parts, False)]
    p = doc.add_paragraph(style="List Bullet")
    for text, bold in parts:
        r = p.add_run(text)
        r.bold = bold
    p.paragraph_format.space_after = Pt(5)
    p.paragraph_format.left_indent = Inches(0.28)
    return p


def table(doc, headers, rows, widths):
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
        run.font.size = Pt(9)
    for row in rows:
        cells = t.add_row().cells
        for i, v in enumerate(row):
            cells[i].width = Inches(widths[i])
            pr = cells[i].paragraphs[0]
            pr.paragraph_format.space_after = Pt(2)
            pr.paragraph_format.space_before = Pt(2)
            txt = str(v)
            b = txt.startswith("*")
            run = pr.add_run(txt.lstrip("*"))
            run.bold = b
            run.font.size = Pt(9)
    doc.add_paragraph().paragraph_format.space_after = Pt(4)
    return t


def build() -> None:
    doc = Document()
    setup(doc)

    para(doc, "Catching Cartels Before the Regulator Does", size=19, bold=True, space_after=2)
    para(doc, "Audit and external validation", size=12, color=GREY, space_after=2)
    para(doc, "Mark Crisci  |  13 October 2026", size=9.5, color=GREY, space_after=14)

    # ---------------------------------------------------------------- intro
    para(doc, "What I did")
    doc.paragraphs[-1].style = doc.styles["Heading 1"]
    para(doc,
         "I did two things with the cartel screening paper. First I checked whether the pipeline "
         "does what the paper says it does. Second I tried to validate the model's output against "
         "data the model has never seen.")
    para(doc,
         "Everything below is reproducible. The scripts are in the repo under "
         "cartel-screening-audit/, and the long versions are in C1 through C4. If you only read "
         "one file, read FINDINGS_SUMMARY.md.")
    para(doc,
         "I have separated what I replicated from what is new, because they are worth different "
         "things, and I have listed the four claims I made and later withdrew. Two of those were "
         "my own measurement errors rather than problems with the pipeline.")

    # ---------------------------------------------------------------- part 1
    para(doc, "1. What I replicated")
    doc.paragraphs[-1].style = doc.styles["Heading 1"]
    para(doc,
         "These confirm work that already existed. They do not produce new claims, and that is "
         "the point of running them.")

    bullet(doc, [("I rebuilt the screened population from the raw OCDS JSON, independently of "
                  "the pipeline's own stages. I get ", False),
                 ("60,998 firms against the manifest's 60,993", True),
                 (", a difference of five, or 0.008%. Nobody had checked the population "
                  "construction against anything before.", False)])
    bullet(doc, [("I checked the arithmetic in the results tables. ", False),
                 ("756 identities across T3, zero failures", True),
                 (": base rate against positives over n, lift at k against precision over base "
                  "rate, recall at k, and every point estimate inside its own bootstrap "
                  "interval. The arithmetic problem that affected the earlier paper does not "
                  "happen here, and I think that belongs in the response to reviewers.", False)])
    bullet(doc, [("I checked whether the regression coefficients are stable between folds. They "
                  "are. The two coefficient vectors correlate at ", False),
                 ("0.895", True),
                 (", and no feature is significantly positive in one fold and significantly "
                  "negative in the other.", False)])
    bullet(doc, [("I chased three numbers in the pipeline's own metrics that looked wrong and "
                  "found all three are fine. The 3,198 dropped rows figure is about 1.1% of rows "
                  "before deduplication, not 33%; it looks alarming only because it is printed "
                  "next to a post-deduplication count. The snapshot date parses correctly for "
                  "all 266 resources. And the two data.gov.ua dataset IDs we use are the same "
                  "dataset.", False)])
    bullet(doc, [("I finished the AMCU register. We now have ", False),
                 ("267 of 267 weekly snapshots against 144 of 264", True),
                 (" in the shipped run. The fix was 1.6 second spacing between requests, "
                  "exponential backoff, and a manifest so a partial run resumes instead of "
                  "restarting.", False)])
    bullet(doc, [("That last one is an honest negative. Recomputing the F1 metrics against the "
                  "fuller label set moves positives from ", False),
                 ("1,745 to 1,764", True),
                 (". Nineteen more, not 609 more. Referee issue R19 is closed and closing it "
                  "changed nothing.", False)])

    # ---------------------------------------------------------------- part 2
    para(doc, "2. What is new")
    doc.paragraphs[-1].style = doc.styles["Heading 1"]

    para(doc, "2.1 The paper's only external validation runs backwards")
    doc.paragraphs[-1].style = doc.styles["Heading 2"]
    para(doc,
         "The DASU table reports monitoring rate and violation rate by score decile, and both "
         "rise with the score. It reads like validation. But tenders per firm rises 24.8 times "
         "from the bottom decile to the top, with a perfect rank correlation, and both published "
         "rates have tenders in the denominator.")
    rich(doc, [("The number that tests whether DASU actually finds more wrongdoing is violations "
                "divided by monitorings: of the audits that happened, how many found something. "
                "That ", False),
               ("falls, from 63.7% to 54.7%, with a rank correlation of -1.000 and p below "
                "0.0001", True),
               (". It is negative in all eight model and fold combinations.", False)])
    para(doc,
         "So conditional on being audited, a top-decile firm's tenders are less likely to be "
         "found irregular than a bottom-decile firm's. The referee told us to drop \"independent "
         "check\" from that heading. This is the number that justifies dropping it rather than "
         "just conceding it.")

    para(doc, "2.2 A replacement validation, from outside the enforcement system")
    doc.paragraphs[-1].style = doc.styles["Heading 2"]
    para(doc,
         "I joined 6.26 million founder, beneficial owner and director records from the Ministry "
         "of Justice company register to the scored firms. No model in the paper has seen "
         "ownership data.")
    rich(doc, [("Top-decile firms are ", False),
               ("6.0 to 6.6 times more owner-interlinked than deciles two through five, among "
                "the 36,111 firms AMCU has never sanctioned", True),
               (". The identity-free model variant reaches 6.46 times. This reaches the 94% of "
                "the population the regulator has never touched, which the DASU check "
                "structurally cannot.", False)])
    para(doc,
         "Limits: only 61.8% of scored firms can be joined, sole traders cannot be joined at all "
         "because the register carries no identifier for them, and 29.1% of AMCU positives are "
         "sole traders. Shared ownership is a screening signal, not proof of collusion.")

    para(doc, "2.3 The standard bid-rigging screens do not work on this data")
    doc.paragraphs[-1].style = doc.styles["Heading 2"]
    para(doc,
         "I ranked the ten single-feature rules by lift over the base rate. The ordering is "
         "identical in both folds. The top four are all activity and identity measures. Every "
         "behavioural screen taken from the collusion-detection literature sits between 1.00 and "
         "1.23 times, which is within noise of ranking at random.")
    rich(doc, [("Two are worse than that. Within-lot bid dispersion, the most cited bid-rigging "
                "screen there is, scores 1.04 and 1.00. Rivals submitting within ten minutes of "
                "each other is ", False),
               ("below chance in both folds", True),
               (", with ROC 0.485 and 0.500, and the firms it ranks highest are less likely to "
                "be sanctioned than a random draw.", False)])
    para(doc,
         "I think the reason is that those screens were designed for sealed-bid auctions. "
         "Prozorro runs an open electronic reverse auction where bidders see the current best "
         "price and revise, so price dispersion and submission timing are produced by the "
         "auction mechanism rather than by the bidders' intent. That is useful to anyone trying "
         "to port these screens, and right now it is sitting in a supplementary table.")

    para(doc, "2.4 The ranking has no economically meaningful price consequence")
    doc.paragraphs[-1].style = doc.styles["Heading 2"]
    para(doc,
         "This is referee issue R9, and it needed a warehouse query that took 39 minutes and "
         "scanned 97.5 GB. For each score decile I computed the median winning bid as a fraction "
         "of the buyer's own announced estimate. Single-lot tenders only, which is what made it "
         "affordable, so it speaks to the small and medium end of the market.")
    table(doc,
          ["Decile", "Median winning bid / estimate", "Single-bidder share", "Buyers", "Buyer HHI"],
          [["1", "*0.9967", "48.6%", "3.2", "0.564"],
           ["2", "0.9664", "33.7%", "4.9", "0.466"],
           ["3", "0.9608", "29.8%", "6.5", "0.419"],
           ["5", "0.9639", "23.1%", "8.8", "0.379"],
           ["7", "0.9673", "20.0%", "14.6", "0.306"],
           ["9", "0.9734", "17.5%", "24.6", "0.256"],
           ["10", "*0.9741", "15.0%", "60.7", "0.231"]],
          [0.75, 2.05, 1.45, 0.85, 1.0])
    rich(doc, [("Across all ten deciles the rank correlation is ", False),
               ("+0.333, p = 0.35", True),
               (", and it is not significant in any of the five models individually. Excluding "
                "decile 1, which is structurally different for the reason below, it reaches "
                "+0.833 with p = 0.005, but the whole range is 0.9608 to 0.9741. That is ", False),
               ("1.3 percentage points of the buyer's estimate", True),
               (". Statistically ordered, economically trivial.", False)])
    rich(doc, [("The sharper test is inside the top decile only: sanctioned firms win at a "
                "median of 0.9709 against 0.9741 for never-sanctioned firms, ", False),
               ("Mann-Whitney p = 0.49", True),
               (". No difference, and the sign is the wrong way round.", False)])
    para(doc,
         "So the ranking does not identify firms that win at higher prices. That is a real limit "
         "on what we can claim and it belongs in the text. A screen that finds coordination but "
         "cannot show a price consequence is still useful to an enforcement agency, but we "
         "cannot sell it as money recovered.")
    para(doc,
         "One descriptive fact worth a line in the paper: across the whole population the median "
         "winner pays about 96 to 97% of the buyer's announced estimate. The auction extracts "
         "roughly three percent at the median, at every score level.")

    para(doc, "2.5 What the score does track: market breadth")
    doc.paragraphs[-1].style = doc.styles["Heading 2"]
    para(doc,
         "The same query found three relationships that are perfectly rank-correlated across all "
         "ten deciles, which I did not expect to be that clean.")
    table(doc,
          ["", "Decile 1", "Decile 10", "Spearman", "p"],
          [["Buyer concentration (HHI)", "0.564", "0.231", "*-1.000", "< 0.0001"],
           ["Distinct buyers", "3.2", "60.7", "*+1.000", "< 0.0001"],
           ["Share of lots with one bidder", "48.6%", "15.0%", "*-1.000", "< 0.0001"]],
          [2.3, 0.95, 1.0, 1.05, 0.9])
    para(doc,
         "High-scoring firms bid widely, to sixty buyers, in contested lots. Low-scoring firms "
         "are captive suppliers: three buyers, half their lots uncontested, and they win 52% of "
         "the time because nobody else turns up.")
    para(doc,
         "Two things follow. It independently settles the decile 1 anomaly I had been chasing: "
         "decile 1 is not a coordination cluster, it is a structurally different population, and "
         "its 0.9967 winning ratio is just what happens when half the lots have one bidder. And "
         "it restates the selection concern precisely, because the score is strongly ordered by "
         "how broadly a firm bids and AMCU also prosecutes firms that bid broadly. The answer to "
         "that is still the ownership validation in 2.2, which survives among the firms the "
         "regulator never touched.")

    para(doc, "2.6 Three problems in the results tables")
    doc.paragraphs[-1].style = doc.styles["Heading 2"]
    rich(doc, [("M7_cs and M3_graphfeat are the same model.", True),
               (" They are identical in all 36 numeric columns in both folds. Correct and Smooth "
                "tuned to a scale of zero on the last training origin, so the code falls through "
                "to the raw prediction. The tables therefore show 21 models where 20 are "
                "distinct, and four rows of T4 compare a model with itself and report p = 1.0. "
                "The tuning grid also has no scale value below 0.5, so \"no improvement\" is "
                "partly a statement about the grid.", False)])
    rich(doc, [("The recall figures in the pair-recovery table are relative to half the known "
                "pairs.", True),
               (" Only 1,050 of 2,072 cartel pairs are in the candidate set, and the recall "
                "columns use the smaller number, so the headline 0.417 is really 21.1% of known "
                "pairs. The more important point for referee R6 is that the firm-level scores "
                "rank pairs at ROC 0.573, barely above chance. The ranking does not tell you "
                "which firms colluded with which, which limits the output to a watchlist rather "
                "than a case.", False)])
    rich(doc, [("The regression's design matrix is rank-deficient.", True),
               (" About a quarter of features sit in groups with byte-identical coefficients, "
                "all of them missingness indicators that are always absent together. Collinear "
                "near-duplicates also take opposite signs inside the same fold, so the "
                "individual odds ratios should not be read as effects.", False)])

    para(doc, "2.7 Enforcement selection, tested as far as the data allows")
    doc.paragraphs[-1].style = doc.styles["Heading 2"]
    para(doc,
         "Per-office detection is uncorrelated with how many training labels that office "
         "supplied. The median rank correlation is -0.095 and none of the six models is "
         "significant. Referee R7 predicts a positive correlation.")
    para(doc,
         "Only 8 of 45 offices have enough test positives to say anything about, and that is "
         "structural rather than a threshold I chose: dropping the floor from 10 positives to 5 "
         "to 3 returns the same eight offices every time, because the other 37 have zero, one or "
         "two. The two central-level bodies are the best detected, not the regional ones, which "
         "is the opposite of what R7 describes.")
    para(doc,
         "The leave-one-office-out retrain that would settle this properly cannot be run here. "
         "It needs the firm feature files, which the build stage writes to a cloud directory and "
         "which are not in the repository.")

    para(doc, "2.8 A warehouse problem anyone querying BRONZE should know about")
    doc.paragraphs[-1].style = doc.styles["Heading 2"]
    rich(doc, [("48.3% of rows in BRONZE_RAW_TENDERS store the payload as a VARCHAR JSON string "
                "rather than a parsed object.", True),
               (" A path expression on a VARCHAR returns null silently. No error, no automatic "
                "parsing. So a direct query finds zero bids in 13.9 million rows and sees 56.8% "
                "of the bid-bearing tenders.", False)])
    para(doc,
         "The pipeline's base query already guards against this, so nothing in the paper is "
         "affected. But it caught me, and it produces a confident wrong answer rather than a "
         "failure, which is worse. It should go in DATA_ACCESS.md.")

    para(doc, "2.9 Two smaller things")
    doc.paragraphs[-1].style = doc.styles["Heading 2"]
    bullet(doc, [("AMCU enforcement collapsed in 2022.", True),
                 (" 199 decisions against 662 in 2021 and 623 in 2023, under a third of normal. "
                  "It shows in the project's own table too, so it is a property of the register "
                  "rather than of either parse. It belongs in the threats table.", False)])
    bullet(doc, [("Court outcomes change.", True),
                 (" 78 records moved in the two weeks to 12 October, 49 gaining an outcome and "
                  "29 having their text revised. Anything built on that field needs refreshing "
                  "rather than doing once.", False)])

    # ---------------------------------------------------------------- part 3
    para(doc, "3. Four claims of mine that I withdrew")
    doc.paragraphs[-1].style = doc.styles["Heading 1"]
    para(doc,
         "I am listing these because a result that survived a retest is worth more than one that "
         "was never retested, and because two of them were my own errors.")
    table(doc,
          ["What I claimed", "What the retest showed"],
          [["The dedup key destroys 743 rows and merges unrelated cartels",
            "Wrong. The pipeline already keys on office, number, date and firm. The real "
            "residual, raw office spelling splitting groups, is 16 of 3,433 groups, 0.47%."],
           ["Ownership enrichment is 3.06 times",
            "My own bug. I capped party names within the scored subset, which let common "
            "Ukrainian person names through. Decile 1 pairs came from names attached to a median "
            "of 376 firms nationally against 57 in the top decile. Capping on national frequency "
            "doubles the result to 6.0 to 6.6 times and removes an anomaly I could not explain."],
           ["287 sanctioned firms are wrongly excluded from the population",
            "Zero. Running the pipeline's exact screen, 1,059 of the 1,315 absent firms have no "
            "in-scope bid in the three-year window and 256 have one or two. My query had counted "
            "distinct tenders at any date, with no method filter, against 56.8% of the bid "
            "records."],
           ["34 annulled sanctions sit in the labels",
            "Withdrawn. My classifier and the pipeline's regex agree on only 11 of the 41 rows "
            "they jointly flag, and both misread skasovano, which attaches to a court's judgment "
            "rather than to AMCU's decision. True range is 11 to 41."]],
          [2.1, 4.3])

    # ---------------------------------------------------------------- part 4
    para(doc, "4. What I need, and what should change")
    doc.paragraphs[-1].style = doc.styles["Heading 1"]

    para(doc, "Ready now")
    doc.paragraphs[-1].style = doc.styles["Heading 3"]
    para(doc,
         "The court annotation sheet is built and waiting for a Ukrainian reader. 424 rows, "
         "sorted so the 30 where the two automatic classifiers disagree come first, then 11 to "
         "confirm and 383 to sample. The real job is 30 rows. It opens straight in Excel and "
         "carries no information about firms beyond the public identifier. It is cheaper and "
         "better defined than the 75-row specification sheet, and it fixes a number the paper "
         "currently gets wrong.")

    para(doc, "From Matt, in priority order")
    doc.paragraphs[-1].style = doc.styles["Heading 3"]
    bullet(doc, [("The firm feature files", True),
                 (", either all six origins or just the F1 pair. With those, the "
                  "leave-one-office-out retrain that closes R7 is a few hours of work using the "
                  "eight offices above as folds, and T3 can be verified against the features "
                  "instead of against itself. This is the most useful single thing to hand "
                  "over.", False)])
    bullet(doc, [("The F2 score files.", True),
                 (" Only F1 is committed, so every result above runs on one fold, and F2 draws "
                  "on the snapshot range where the old throttling was worst.", False)])
    bullet(doc, [("A larger warehouse for two queries, or permission for one read-only view in a "
                  "dev namespace.", True),
                 (" The parse guard means every scan re-parses 13.9 million JSON strings, so one "
                  "query costs 35 to 60 minutes on the extra-small warehouse. A view fixes it "
                  "permanently and costs nothing to store, but it is a write, so I have not "
                  "created one.", False)])

    para(doc, "Changes I would make to the manuscript")
    doc.paragraphs[-1].style = doc.styles["Heading 3"]
    for t in [
        "Drop the DASU validation claim and put the ownership result in its place.",
        "Move the single-screen finding into the main text with the auction-mechanism "
        "explanation.",
        "State plainly that the ranking carries no economically meaningful price gradient, with "
        "the 1.3 point range and the p = 0.49 within-top-decile test.",
        "Remove M7_cs from the tables and the figure legend, or widen its grid and report what "
        "comes out.",
        "State the 50.7% pair-recovery ceiling and the pair-level ROC of 0.573 in the text.",
        "Collapse the co-missing indicator groups and stop reporting per-feature odds ratios "
        "marginally.",
        "Update coverage to 267 of 267, and add the 2022 enforcement collapse and the mutable "
        "court field to the threats table.",
        "Rewrite the limitation about the 43% of sanctioned firms that never enter the "
        "evaluation. They are excluded by the three-year activity window and the three-bid "
        "threshold, so precision is measured on the active, repeat-bidding part of the market by "
        "design rather than by accident.",
    ]:
        bullet(doc, t)

    # ------------------------------------------------------------ addendum
    doc.add_page_break()
    para(doc, "Addendum, 15 October 2026")
    doc.paragraphs[-1].style = doc.styles["Heading 1"]
    para(doc,
         "Four things landed after this audit was written. They are results rather than "
         "corrections, and they are set out in full in Mark_Crisci_Results_To_Date.docx.")
    bullet(doc, [("Recurring co-bidders share owners 24 times more often than chance. ", True),
                 ("150,994 pairs of in-scope firms bid on three or more of the same lots. "
                  "0.546% of them share an owner against 0.022% of a random re-pairing of the "
                  "same firms, Fisher p = 1.5e-91. The control re-pairs the ring firms "
                  "themselves, so the result is not an artefact of those firms being busier. "
                  "This closes the last of the professor's questions.", False)])
    bullet(doc, [("The violation codes DASU stopped recording can be recovered. ", True),
                 ("Temporal micro F1 0.836 over 19 codes, applied to the 10,736 post-break "
                  "conclusions that found a violation and carry no code, 87.1% of which now "
                  "have one.", False)])
    bullet(doc, [("Fourteen categories of post-2024 violation are named and defined, ", True),
                 ("six of which have no code in the 2018 dictionary. Coverage is 10.7% of the "
                  "corpus uncovered under the reproducible test and 43.0% under the judgement "
                  "test.", False)])
    bullet(doc, [("What auditors find has shifted, not just how they record it. ", True),
                 ("After correcting for classifier error, four codes move more than five "
                  "points, away from tender-documentation defects and towards disclosure "
                  "failures. Rank correlation of the two distributions is +0.636, p = 0.035.",
                  False)])
    para(doc,
         "One warning for anyone writing warehouse queries. BRONZE_RAW_TENDERS stores 48.3% of "
         "its 28,779,842 rows as VARCHAR JSON rather than OBJECT, and a path expression "
         "against a VARCHAR returns NULL with no error. A direct bids lookup therefore sees "
         "56.8% of the bid-bearing tenders and reports it as the whole. Every query needs a "
         "type guard.")

    doc.add_paragraph()
    p = para(doc,
             "Scripts, result files and the long write-ups are on branch mark/audit under "
             "cartel-screening-audit/.",
             size=9, color=GREY)
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT

    OUT.parent.mkdir(parents=True, exist_ok=True)
    doc.save(OUT)
    plainify(OUT)   # black Times New Roman, no shading
    print(f"wrote {OUT}")


if __name__ == "__main__":
    build()
