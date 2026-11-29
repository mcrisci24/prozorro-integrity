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
        "product group and period. Leave utilities in and it reverses, 0.86. At the level of single pairs the link "
        "is real: 36.7 percent of our favoured pairs also got a large direct award from that buyer, against 19.6 "
        "percent of comparable pairs. Case A is one of those. "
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
    "m_map": [
        ("Reading text (NLP)", TEAL, [
            ("Text classification:", "TF-IDF and one logistic regression per code. F1 0.838, AUC 0.987."),
            ("Prevalence correction:", "adjusted classify-and-count. Disclosure failures 23% raw, 32.6% corrected."),
            ("Topic modelling (NMF):", "found 546 Ukraine Facility findings that no 2018 code covers."),
            ("Clustering (k-means):", "best fit is 10 groups, split-half agreement 0.794."),
            ("Entity extraction:", "rules for names, firms and codes; 68.4% of audits name a company."),
            ("LLM benchmark:", "micro F1 0.857 against 0.878 for TF-IDF. Not worth paying for.")]),
        ("Predicting outcomes", SEA, [
            ("Logistic regression:", "who wins a lot, AUC 0.841; who AMCU sanctions next, 0.752."),
            ("Random forest (400 trees):", "0.762, the best learner, within 0.01 of logistic regression."),
            ("Gradient boosting:", "0.730 deep, 0.662 shallow; it stopped after 1 to 4 trees."),
            ("Neural networks:", "0.754 and 0.751, with one and two hidden layers."),
            ("Firm size alone:", "0.758. Matched on size, behaviour still predicts (0.680), but 5 of 7 signals "
                                 "point the wrong way.")]),
        ("No fitted model", INK, [
            ("Poisson test, 1% false discovery:", "favoured suppliers; DASU precision 54.6%, 1.4x."),
            ("Fisher and Mantel-Haenszel tests:", "every 'X% vs Y%', within strata; shared owners 8.4x, p = 3e-12."),
            ("Network components:", "172 of 179 shared-owner groups are single pairs."),
            ("Calibrated rules:", "10+ lots and a tie, 10.3x; cheapest bid lost, 99% recall."),
            ("Exact joins:", "court case numbers name convicted people (C18).")]),
    ],
    "m_map_notes": (
        "Before the details, here is every model in the project, grouped by family, because each one was chosen "
        "by testing it against something simpler or more complex. "
        "On the left, reading text. A classifier recovers DASU's violation codes; a prevalence correction stops its "
        "mistakes from biasing the counts; topic modelling and k-means clustering look for categories the official "
        "list does not have; rule-based extraction pulls people and companies out of the text; and a benchmark "
        "checks whether a large language model would do better. "
        "In the middle, prediction. Logistic regression does most of the work. For the AMCU forecast I also tried a "
        "random forest of 400 trees, gradient boosting and two neural networks. They all land within about 0.01 of "
        "each other, and firm size alone does as well, which tells us the limit is the label. Matched on size, "
        "behaviour still predicts, at 0.680, but five of seven signals point the wrong way. "
        "On the right, the tools with no fitted model: statistical tests, network components, calibrated rules and "
        "exact joins. Nothing there can overfit, and every flag can be explained in one sentence."),
    "m_text_notes": (
        "Two things the text model showed. "
        "In late 2024 DASU stopped coding its findings: 81 percent were coded in the third quarter, 3 percent in the "
        "fourth, and none by 2025. The conclusions kept coming, so the model reads them. "
        "But a classifier makes mistakes, and if you just count its labels the mix is biased. Adjusted "
        "classify-and-count corrects for the model's known error rates. Corrected, disclosure failures are 32.6 "
        "percent of findings after the break, against 23 percent if you count raw. Four codes move more than five "
        "points, and the rank correlation between before and after is only 0.636. So the violation mix genuinely "
        "changed, from document defects towards disclosure failures, not just the record-keeping. "
        "Second, topic modelling with no labels found 546 findings about the EU's 2024 Ukraine Facility. No code "
        "on the 2018 list covers more than 31 percent of them: a whole category the official list could never hold."),
    "m_ent_notes": (
        "Two more text methods. "
        "On the left, who the audits name. Rule-based extraction looks for Ukrainian full names, initials, company "
        "legal forms and 8-digit company codes across all 22,038 conclusions, and links them to the 6.26-million-row "
        "owner register. 68 percent of conclusions name a company, 22 percent a person, and 17 percent quote a "
        "company code. There are 7,585 distinct people; 1,039 appear in two or more audits, and 858 of those hold "
        "a registered company position. Companies are named three times as often as people, so the useful path is "
        "from the finding to the company, its owners and their other companies. The first version missed the "
        "initials form, and adding it doubled every count. "
        "On the right, is an LLM worth paying for? On the same 60 held-out audits with the codes hidden, a large "
        "language model scored 0.857 micro F1 and 0.639 macro F1. Our TF-IDF model scored 0.878 and 0.719. The "
        "LLM was no better, so we did not pay for 10,736 API calls. The classical model was a tested choice."),
    "m_dasu": (
        "Now the models I built, starting with the strongest. Along the top is how to read the scores: precision is "
        "how often a flag is right, recall or true positive rate is how much of the real thing we find, the false "
        "positive rate is how often we flag something innocent, and F1 balances precision and recall. "
        "DASU writes a conclusion for every audit, but 10,736 of them had no usable violation code, so nobody could "
        "count what auditors actually find. I trained one logistic regression per violation code on the words of the "
        "conclusion, on audits before October 2023, and tested it once on 2,038 later audits. "
        "ROC AUC is 0.987. Precision is 82 percent and recall 86 percent, F1 0.838, and the false positive rate is "
        "1.6 percent. On the right are the actual counts: 2,461 codes correctly assigned, 538 wrongly assigned, and "
        "414 missed, out of almost 37,000 decisions. "
        "In plain terms: 93 percent of audits get at least one code right, and 65 percent get the exact set. Rare codes "
        "are harder, which is why the per-code average F1 is lower, 0.690. "
        "This model now codes the backlog in the dashboard: 9,726 of the 10,736 audits get a code."),
    "m_winner": (
        "The second model asks who wins a competitive lot. The question was whether Prozorro works as a price "
        "auction, or whether familiar firms win regardless, and whether an AMCU sanction changes that. "
        "It is a logistic regression on every bid: how the price compares with the rivals, the firm's track record, "
        "its size, and how many rivals there are. I trained it on pre-war bids and tested it on 817,000 wartime bids. "
        "It reaches an AUC of 0.841, with precision and recall both about 73 percent, F1 0.731, and a false positive "
        "rate of 14 percent. "
        "The chart shows what drives that. Price alone gets 0.795; track record alone only 0.565. So price decides "
        "most awards. But familiarity still counts: the cheapest newcomer loses about one time in three, while the "
        "cheapest familiar firm loses only 5 to 7 percent of the time. "
        "Sanctions do work. Inside a sanction window a firm's cheapest bid wins 47 percent of the time, against 75 "
        "percent for a never-sanctioned firm. But only 753 bids fall in a window, so adding sanction status does not "
        "improve the prediction at all. A variable can matter for policy without mattering for prediction."),
    "m_amcu": (
        "The third model asks which firms AMCU will rule against next, so that its few investigators can start with "
        "the most likely ones. "
        "It is a logistic regression on 27 features of how pairs of firms bid together from 2019 to 2022, with the "
        "outcome an AMCU decision from 2023 on. I split by firm, so no firm is in both training and test, and used the "
        "test set of 3,956 firms once. "
        "AUC is 0.752. If AMCU took the top 10 percent of firms the model ranks, 396 firms, 192 would be firms it later "
        "sanctioned: precision 48.5 percent against a base rate of 17.6, which is 2.8 times better than random. It "
        "would miss 503, so recall is 28 percent, and it would wrongly flag 204, a false positive rate of 6 percent. "
        "F1 is 0.352. "
        "The chart on the left is the honest part. I tried seven learners on the same split: random forests, boosting, "
        "neural networks. All land between 0.66 and 0.76, and firm size alone gets 0.758. AMCU mostly investigates "
        "big, active firms, so the label limits any model, not the algorithm. "
        "I also found and fixed a leak while scoring: the saved file had counted firms that straddle the splits as "
        "test, which made it look like 0.792. The numbers here use the true test set."),
    "m_failed": [
        {"head": "Company review score",
         "why": "Why: rank every firm by how unusual it is.",
         "fail": "First version: ROC AUC 0.558, worse than firm size alone (0.634). Dropped.",
         "rule": "Replaced by: flag any shared owner, phone or email",
         "tiles": [("0.590", "ROC AUC", TEAL), ("7.1%", "precision (base 3.5%)", TEAL),
                   ("33.9%", "recall = true pos. rate", TEAL), ("16.0%", "false positive rate", TERRA),
                   ("0.118", "F1", TEAL), ("551 / 7,189", "true / false positives", MUTED)],
         "after": "46,562 firms tested forward. At the same firm size: 6.5% vs 3.0% later sanctioned. Two ties: 13.2% (3.9x)."},
        {"head": "Surprise-award detector",
         "why": "Why: if the model gave the winner a low chance, was the award bent?",
         "fail": "ROC AUC 0.467 on DASU's award findings: no better than chance, because the two findings point "
                 "opposite ways.",
         "rule": "Replaced by: flag a lot where the cheapest bid lost",
         "tiles": [("99.0%", "recall = true pos. rate", TEAL), ("7.1%", "precision (base 3.6%)", TEAL),
                   ("47.8%", "false positive rate", TERRA), ("0.133", "F1", TEAL), ("2.0x", "lift", TEAL),
                   ("0.525", "model AUC inside those lots", MUTED)],
         "after": "Against DASU's 'unlawful rejection' on 8,328 audited tenders. Nothing ranks further inside the "
                  "flagged lots, so it is a queue in the Tender X-ray, not a score."},
    ],
    "m_failed_notes": (
        "Two models failed, and I report them because negative results matter. "
        "On the left, a score for how unusual a company is. The first version scored 0.558 on firms tested forward, "
        "worse than firm size alone at 0.634. So I dropped it and replaced it with a simple rule: flag any firm with a "
        "shared owner, phone or email with a rival. Of the 46,562 firms tested, it flags 7,740. 551 were later "
        "sanctioned, 7.1 percent against a base rate of 3.5, and it finds a third of all later-sanctioned firms. The "
        "cost is a 16 percent false positive rate. Compared with firms of the same size, flagged firms are sanctioned "
        "6.5 against 3 percent, and with two ties, 13 percent. "
        "On the right, I tried to turn the winner model into a detector: if it gave the winner a low chance, was the "
        "award bent? It scored 0.467, no better than chance, because DASU's two award findings point in opposite "
        "directions. What works is a plain rule, the cheapest bid lost. It catches 99 percent of DASU's "
        "unlawful-rejection findings, at twice the base rate, but it flags almost half of all lots, and nothing ranks "
        "further inside them. So it is a review queue in the Tender X-ray, not a score. "
        "Both replacements were chosen after the failure, on the same test, so treat them as optimistic until they "
        "are rechecked on new decisions."),
    "m_clusters": [
        ("Shared-owner network: rings or pairs?", "172 of 179",
         "connected groups are a single pair of firms; 5 have three firms and 2 have four. So these are pairs, not "
         "rings, and every screen works on pairs."),
        ("Bid timing: one hand behind both bids?", "38 pairs",
         "always filed within 10 minutes on 10+ shared lots; chance predicts about 0. Either firm sanctioned: 26.3% vs "
         "13.4% (p = 0.029). Both: 0%. Adds 0.002 AUC, so dropped."),
    ],
    "m_clusters_notes": (
        "Some questions have no label to predict, so I used clustering. "
        "On the left, DASU's audit texts. The aim was to find kinds of violation that the official codes miss. I "
        "compared two methods, k-means and NMF, for 4 to 24 groups, and judged them by split-half agreement: fit on "
        "two separate halves of the data and check whether the groupings agree, measured by the adjusted Rand index. "
        "The best was k-means with 10 groups, at 0.794. The 14-group fit we had used scores 0.618: admissible, but "
        "arbitrary. A 4-group fit scored 0.911 only by putting two thirds of the audits in one group, so stability "
        "alone rewards a blob. The structure is soft, but the 14-group fit did find two groups, 10.7 percent of "
        "audits, that no official code covers. "
        "Top right, the professor asked whether the same ring of companies always bids together. Clustering the "
        "network of firms that share an owner gives 179 connected groups. 172 are a single pair; none has more than "
        "four firms. So the structure is pairs, not rings. "
        "Bottom right, bid timing. 38 pairs filed within ten minutes of each other on every one of ten or more shared "
        "lots, where chance predicts none. But not one of them has both firms sanctioned, and timing added only 0.002 "
        "to the model's AUC, so I dropped it."),
    "m_rules_notes": (
        "The last set of tools are tests and rules, with no fitted model at all, so every flag can be explained in "
        "one sentence. "
        "The top table is the favouritism test: a Poisson test of whether a supplier wins far more at one buyer, or "
        "with one officer, than its record elsewhere predicts, with a 1 percent false-discovery control. Against "
        "DASU's finding that the bid should have been rejected, flagged buyer relationships are right 54.6 percent of "
        "the time against a base rate of 39, 137 true positives and 114 false positives. The lift is modest, 1.4 "
        "times, because DASU only audits tenders it already suspects. "
        "The bottom table answers 'any dot bigger than this, look into it'. The label is both firms of a pair later "
        "ruled against by AMCU, 1.2 percent of pairs. The size of the dot alone, pairs that met on 20 or more lots, "
        "gets only 1.7 times. A tie is what matters: a shared owner, phone or email gives 8.6 times, and ten or more "
        "shared lots plus a tie gives 10.3 times, with a false positive rate of 0.06 percent. "
        "Recall is low by design, under 3 percent for the tie rules, because careful actors use nominee owners and "
        "separate phones. These rules tell an investigator where to look first, never who is guilty."),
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
OTHERS = ("[Peter]", "[Matt]")   # speaker tags in the notes; untagged sections are Mark's
_NOTES_BODY = None   # set by insert_nlp_slides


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
    """Off: Mark removed the footer and the source line from every slide (17 Nov). Sources stay in the notes and P6."""
    return
    text(slide, 0.7, 6.98, 9.5, 0.3, FOOT, size=10, color=MUTED, name="Footer")
    text(slide, 12.0, 6.98, 0.63, 0.3, str(n), size=10, color=MUTED, align=PP_ALIGN.RIGHT, name="Slide number")
    if source:
        text(slide, 0.7, 6.62, 11.9, 0.3, source, size=10, color=MUTED, italic=True, name="Sources")


def notes(slide, t, heading=None):
    """Speaker notes, also collected into the word-for-word script."""
    ns = slide.notes_slide
    if ns.notes_placeholder is None and _NOTES_BODY is not None:
        # the hand-edited deck's notes master has no body placeholder; reuse one from an existing notes page
        from copy import deepcopy
        ns.shapes._spTree.append(deepcopy(_NOTES_BODY))
    ns.notes_text_frame.text = t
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


def tiles(slide, x, y, items, w=2.1, h=1.0, gap=0.12, per_row=3, big=24, lab=10.5, fill=CARD):
    """Metric tiles: (value, label, colour)."""
    for k, (v, l, col) in enumerate(items):
        xx, yy = x + (k % per_row) * (w + gap), y + (k // per_row) * (h + gap)
        box(slide, xx, yy, w, h, fill, MSO_SHAPE.ROUNDED_RECTANGLE)
        text(slide, xx + 0.16, yy + 0.08, w - 0.25, h * 0.5, v, size=big, color=col, font=HEAD, bold=True)
        text(slide, xx + 0.16, yy + h * 0.56, w - 0.25, h * 0.42, l, size=lab, color=BODY)


def confusion(slide, x, y, tp, fn, fp, tn, caption):
    """A 2 x 2 confusion matrix with counts, flagged columns against actual rows."""
    text(slide, x, y, 6.6, 0.3, caption, size=12, color=MUTED, italic=True)
    lw, cw, ch = 1.45, 2.2, 0.74
    y0 = y + 0.36
    for c, lab in enumerate(("flagged", "not flagged")):
        text(slide, x + lw + c * (cw + 0.08), y0, cw, 0.28, lab, size=11.5, color=MUTED, bold=True, align=PP_ALIGN.CENTER)
    for r, (lab, cells) in enumerate([
            ("actually positive", [(tp, "true positives", TEAL), (fn, "missed (false negatives)", MUTED)]),
            ("actually negative", [(fp, "false positives", TERRA), (tn, "true negatives", MUTED)])]):
        yy = y0 + 0.32 + r * (ch + 0.08)
        text(slide, x, yy, lw - 0.12, ch, lab, size=11.5, color=MUTED, bold=True, anchor=MSO_ANCHOR.MIDDLE, align=PP_ALIGN.RIGHT)
        for c, (v, l, col) in enumerate(cells):
            xx = x + lw + c * (cw + 0.08)
            box(slide, xx, yy, cw, ch, CARD, MSO_SHAPE.ROUNDED_RECTANGLE)
            text(slide, xx, yy + 0.05, cw, 0.4, f"{v:,}", size=20, color=col, font=HEAD, bold=True, align=PP_ALIGN.CENTER)
            text(slide, xx, yy + 0.45, cw, 0.25, l, size=10.5, color=BODY, align=PP_ALIGN.CENTER)


def hbar(slide, x, y, w, h, cats, vals, colours, title_text, fmt="0.000"):
    """Native horizontal bar chart, first category at the top."""
    cd = CategoryChartData()
    cd.categories = list(reversed(cats))
    cd.add_series("v", list(reversed(vals)))
    ch = slide.shapes.add_chart(XL_CHART_TYPE.BAR_CLUSTERED, Inches(x), Inches(y), Inches(w), Inches(h), cd).chart
    ch.has_title = True
    ch.chart_title.text_frame.text = title_text
    f = ch.chart_title.text_frame.paragraphs[0].runs[0].font
    f.size, f.bold, f.name = Pt(12.5), True, TEXT
    f.color.rgb = rgb(INK)
    ch.has_legend = False
    pl = ch.plots[0]
    pl.gap_width = 45
    pl.has_data_labels = True
    pl.data_labels.number_format, pl.data_labels.number_format_is_linked = fmt, False
    pl.data_labels.position = XL_LABEL_POSITION.OUTSIDE_END
    pl.data_labels.font.size = Pt(11)
    pl.data_labels.font.color.rgb = rgb(INK)
    for i, pt in enumerate(pl.series[0].points):
        pt.format.fill.solid()
        pt.format.fill.fore_color.rgb = rgb(list(reversed(colours))[i])
    ch.value_axis.visible = False
    ch.value_axis.has_major_gridlines = False
    ch.value_axis.minimum_scale = 0
    ch.category_axis.tick_labels.font.size = Pt(11)
    ch.category_axis.tick_labels.font.color.rgb = rgb(BODY)
    ch.category_axis.format.line.fill.background()
    return ch


def grid(slide, x, y, widths, header, rows, size=12, row_h=0.36, strong=()):
    """Native table: dark header, light banding, numbers right-aligned."""
    shp = slide.shapes.add_table(len(rows) + 1, len(header), Inches(x), Inches(y), Inches(sum(widths)),
                                 Inches(row_h * (len(rows) + 1)))
    tbl = shp.table
    for j, wd in enumerate(widths):
        tbl.columns[j].width = Inches(wd)
    for i, row in enumerate([header] + rows):
        tbl.rows[i].height = Inches(row_h)
        for j, v in enumerate(row):
            c = tbl.cell(i, j)
            c.fill.solid()
            c.fill.fore_color.rgb = rgb(STRIP if i == 0 else (CARD if i % 2 else WHITE))
            c.margin_left = c.margin_right = Inches(0.08)
            c.margin_top = c.margin_bottom = Inches(0.03)
            c.vertical_anchor = MSO_ANCHOR.MIDDLE
            p = c.text_frame.paragraphs[0]
            p.alignment = PP_ALIGN.LEFT if j == 0 else PP_ALIGN.RIGHT
            r = p.add_run()
            r.text = v
            r.font.size, r.font.name = Pt(size), TEXT
            r.font.bold = i == 0 or (i - 1) in strong
            r.font.color.rgb = rgb(WHITE if i == 0 else (INK if (i - 1) in strong else BODY))


def why_how(slide, x, y, w, h, why, how):
    text(slide, x, y, w, h, [[("Why", {"bold": True, "color": TEAL, "size": 12})], why,
                             [("How", {"bold": True, "color": TEAL, "size": 12})], how], size=13.5, space_after=3)


def cbar(slide, x, y, w, h, cats, series, colours, title_text, fmt="0.0", legend=True):
    """Native clustered column chart with several series."""
    cd = CategoryChartData()
    cd.categories = cats
    for name, vals in series:
        cd.add_series(name, vals)
    ch = slide.shapes.add_chart(XL_CHART_TYPE.COLUMN_CLUSTERED, Inches(x), Inches(y), Inches(w), Inches(h), cd).chart
    ch.has_title = True
    ch.chart_title.text_frame.text = title_text
    f = ch.chart_title.text_frame.paragraphs[0].runs[0].font
    f.size, f.bold, f.name = Pt(12.5), True, TEXT
    f.color.rgb = rgb(INK)
    ch.has_legend = legend
    if legend:
        from pptx.enum.chart import XL_LEGEND_POSITION
        ch.legend.position = XL_LEGEND_POSITION.BOTTOM
        ch.legend.include_in_layout = False
        ch.legend.font.size = Pt(11)
    pl = ch.plots[0]
    pl.gap_width, pl.overlap = 60, -10
    pl.has_data_labels = True
    pl.data_labels.number_format, pl.data_labels.number_format_is_linked = fmt, False
    pl.data_labels.position = XL_LABEL_POSITION.OUTSIDE_END
    pl.data_labels.font.size = Pt(10.5)
    for ser, col in zip(pl.series, colours):
        ser.format.fill.solid()
        ser.format.fill.fore_color.rgb = rgb(col)
    ch.value_axis.visible = False
    ch.value_axis.has_major_gridlines = False
    ch.category_axis.tick_labels.font.size = Pt(11)
    ch.category_axis.tick_labels.font.color.rgb = rgb(BODY)
    return ch


def slide_model_map(s):
    """Every model in the project by family, so nothing from the October model section is missing."""
    title(s, "Every model we used, by family")
    text(s, 0.7, 1.22, 11.9, 0.3, "Each was tested against something simpler or more complex, on data it had not seen.",
         size=13, color=MUTED, italic=True)
    for i, (head, col, rows) in enumerate(CASES["m_map"]):
        x = 0.7 + i * 4.04
        box(s, x, 1.7, 3.85, 4.8, CARD, MSO_SHAPE.ROUNDED_RECTANGLE)
        text(s, x + 0.25, 1.85, 3.4, 0.45, head, size=17, color=col, font=HEAD, bold=True)
        for j, (name, res) in enumerate(rows):
            text(s, x + 0.25, 2.42 + j * 0.68, 3.4, 0.66, [[(name + " ", {"bold": True, "color": INK}), (res, {})]],
                 size=11.5)
    notes(s, CASES["m_map_notes"])


def slide_text_findings(s):
    title(s, "What the text model revealed")
    text(s, 0.7, 1.22, 11.9, 0.3, "DASU stopped coding its findings in late 2024: 81.1% coded in Q3, 3.4% in Q4, none by 2025. "
         "The model reads the text instead.", size=13, color=MUTED, italic=True)
    cbar(s, 0.55, 1.7, 7.0, 4.8, ["Cancellations", "Document form", "Public disclosure", "Awarded wrongly", "Bidding documents"],
         [("Before the break", (13.9, 14.4, 20.1, 39.4, 42.4)), ("After, corrected for model error", (2.0, 4.4, 32.6, 36.7, 21.4))],
         [MUTED, TEAL], "Share of DASU findings by violation type (%)")
    box(s, 7.85, 1.7, 4.78, 2.25, CARD, MSO_SHAPE.ROUNDED_RECTANGLE)
    text(s, 8.1, 1.85, 4.3, 0.4, "Corrected, not raw", size=17, color=INK, font=HEAD, bold=True)
    text(s, 8.1, 2.3, 4.3, 1.6, "A classifier misses some findings, so raw counts are biased. Adjusted classify-and-count "
         "corrects for the model's error: disclosure failures are 23% raw, 32.6% corrected. Four codes move more than "
         "5 points (rank correlation before vs after 0.636, p = 0.035).", size=12.5, color=BODY)
    box(s, 7.85, 4.1, 4.78, 2.4, CARD, MSO_SHAPE.ROUNDED_RECTANGLE)
    text(s, 8.1, 4.25, 4.3, 0.4, "A category the 2018 list cannot hold", size=17, color=INK, font=HEAD, bold=True)
    text(s, 8.1, 4.7, 4.3, 0.6, "546", size=30, color=TEAL, font=HEAD, bold=True)
    text(s, 8.1, 5.35, 4.3, 1.1, "findings on the EU's 2024 Ukraine Facility, found by topic modelling (NMF). No 2018 "
         "code covers more than 31% of them.", size=12.5, color=BODY)
    notes(s, CASES["m_text_notes"])


def slide_entities_llm(s):
    title(s, "Names in the text, and is an LLM worth it?")
    box(s, 0.7, 1.45, 5.81, 5.05, CARD, MSO_SHAPE.ROUNDED_RECTANGLE)
    text(s, 1.0, 1.6, 5.2, 0.45, "Who the audits name", size=18, color=INK, font=HEAD, bold=True)
    text(s, 1.0, 2.05, 5.2, 0.8, "Rule-based extraction of Ukrainian full names, initials, company legal forms and 8-digit "
         "codes over all 22,038 conclusions, linked to the 6.26M-row owner register.", size=12, color=MUTED, italic=True)
    tiles(s, 1.0, 2.95, [("68.4%", "name a company", TEAL), ("22.3%", "name a person", TEAL), ("17.0%", "quote a company code", TEAL),
                         ("7,585", "distinct people", TEAL), ("1,039", "in 2+ audits", TEAL), ("858", "of them hold a company post", TEAL)],
          w=1.65, h=0.95, gap=0.12, big=20, lab=10, fill=WHITE)
    text(s, 1.0, 5.2, 5.2, 1.2, "Companies are named three times as often as people, so the useful link is finding, then "
         "company, then owners, then their other companies. Adding the initials form doubled every count.", size=12.5, color=BODY)
    box(s, 6.82, 1.45, 5.81, 5.05, CARD, MSO_SHAPE.ROUNDED_RECTANGLE)
    text(s, 7.12, 1.6, 5.2, 0.45, "Is an LLM worth paying for?", size=18, color=INK, font=HEAD, bold=True)
    text(s, 7.12, 2.05, 5.2, 0.6, "Same 60 held-out audits, codes hidden: a large language model against our TF-IDF model.",
         size=12, color=MUTED, italic=True)
    cbar(s, 6.95, 2.6, 5.55, 2.85, ["micro F1", "macro F1"], [("LLM", (0.857, 0.639)), ("TF-IDF model", (0.878, 0.719))],
         [MUTED, TEAL], "F1 on the same 60 audits", fmt="0.000")
    text(s, 7.12, 5.55, 5.2, 0.9, "The LLM scored lower on both, so we did not pay for 10,736 API calls. The classical model "
         "was a tested choice.", size=12.5, color=BODY)
    notes(s, CASES["m_ent_notes"])


def _first_text(sl):
    for sh in sl.shapes:
        if sh.has_text_frame and sh.text_frame.text.strip():
            return sh.text_frame.text.strip().split("\n")[0]
    return ""


def insert_nlp_slides() -> None:
    """Add the three model slides to the hand-edited deck without touching any existing slide."""
    prs = Presentation(OUT)
    heads = [_first_text(sl) for sl in prs.slides]
    if any(h.startswith("Every model we used") for h in heads):
        print("model-map slides already in the deck; nothing inserted")
        return
    idx = next(i for i, h in enumerate(heads) if h.startswith("Reading DASU"))
    global _NOTES_BODY
    for sl in prs.slides:
        if sl.has_notes_slide and sl.notes_slide.notes_placeholder is not None:
            _NOTES_BODY = sl.notes_slide.notes_placeholder._element
            break
    blank = prs.slide_layouts[6]
    for fn in (slide_model_map, slide_text_findings, slide_entities_llm):
        fn(prs.slides.add_slide(blank))
    lst = prs.slides._sldIdLst
    a, b, c = list(lst)[-3:]
    for e in (a, b, c):
        lst.remove(e)
    lst.insert(idx, a)        # the map goes before the DASU coder
    lst.insert(idx + 2, b)    # the text findings and the entities/LLM slide after it
    lst.insert(idx + 3, c)
    prs.save(OUT)
    print(f"inserted 3 slides at {idx + 1}, {idx + 3}, {idx + 4}; deck now {len(prs.slides)} slides")


SCRIPT_MARK_MD = DELIV / "Buyer_Steering_Script_Mark_Nov2026.md"
SCRIPT_MARK_DOCX = DELIV / "Buyer_Steering_Script_Mark_Nov2026.docx"


def write_mark_script() -> None:
    """Mark's parts only, each with the line Peter hands over on."""
    mine = [(i, h, t) for i, h, t in SCRIPT if not t.startswith(OTHERS)]
    words = sum(len(t.split()) for _, _, t in mine)
    lines = ["# Mark's parts: presentation script", "",
             f"Goes with `{OUT.name}`", "",
             f"Slides {', '.join(str(i) for i, _, _ in mine)}: about {words:,} words, roughly {round(words / 130)} minutes. "
             "Peter and Matt take the others. Where you take over, the cue is their last line.", "", "---", ""]
    notes_by = {i: t for i, _, t in SCRIPT}
    for i, h, t in mine:
        lines += [f"## Slide {i}. {h}", ""]
        if notes_by.get(i - 1, "").startswith(OTHERS):
            who = notes_by[i - 1][1:notes_by[i - 1].index("]")]
            cue = notes_by[i - 1].rstrip().split(". ")[-1]
            lines += [f"*Cue: {who} ends slide {i - 1} with \"{cue}\"*", ""]
        lines += [t, ""]
    SCRIPT_MARK_MD.write_text("\n".join(lines), encoding="utf-8")
    print(f"wrote {SCRIPT_MARK_MD}  ({words:,} words)")
    try:
        from build_methods_docx import build as md_to_docx
        md_to_docx(SCRIPT_MARK_MD, SCRIPT_MARK_DOCX)
    except Exception as e:
        print(f"  Word copy not written: {e}")


def script_from_deck() -> None:
    """The script from the deck as it stands (Mark edits the notes by hand)."""
    SCRIPT.clear()
    for i, sl in enumerate(Presentation(OUT).slides, 1):
        if sl._element.get("show") == "0":   # hidden backup slides are not part of the talk
            continue
        t = sl.notes_slide.notes_text_frame.text.strip() if sl.has_notes_slide else ""
        SCRIPT.append((i, _first_text(sl), t))
    write_script()
    write_mark_script()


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

    # 2 -------------------------------------------------------------- two lenses, and why not raw concentration
    s = new()
    title(s, "Two studies, one market, opposite sides")
    for i, (who, q, rows, col) in enumerate([
        ("Peter  ·  Study A: the buyer",
         "Does a buyer send far more money to one supplier than its regional peers do?",
         [("Data", "all awards: 27.75M, 208,287 buyer-years, 2018 to 2025"),
          ("Expectation", "neighbouring buyers in the same sector, volume-adjusted"),
          ("Favoured vendor", "5x or more the peer market share (FDR q < 0.05)")], TEAL),
        ("Mark  ·  C2 to C21: the bidders",
         "Who bids against whom, and are they really rivals?",
         [("Data", "competitive lots with bids 2019 to 2026, EDR, bid contacts"),
          ("Expectation", "the supplier's own record at other buyers and officers"),
          ("Checked against", "AMCU bid-rigging decisions and DASU audit findings")], SEA)]):
        x = 0.7 + i * 6.12
        box(s, x, 1.45, 5.81, 3.55, CARD, MSO_SHAPE.ROUNDED_RECTANGLE)
        text(s, x + 0.35, 1.62, 5.1, 0.45, who, size=19, color=col, font=HEAD, bold=True)
        text(s, x + 0.35, 2.08, 5.1, 0.7, q, size=15, color=INK, italic=True)
        for j, (lead, rest) in enumerate(rows):
            text(s, x + 0.35, 2.85 + j * 0.7, 5.1, 0.68, [[(lead, {"bold": True, "color": INK, "size": 12})], [(rest, {})]],
                 size=13.5, space_after=1)
    box(s, 0.7, 5.15, 11.93, 1.35, CARD, MSO_SHAPE.ROUNDED_RECTANGLE)
    for i, (big, lab) in enumerate([("2,067", "median buyer HHI (Peter)"),
                                    ("39.5%", "of buyer-years above the 2,500 antitrust line (Peter)"),
                                    ("35%", "median share of the largest supplier (Peter)")]):
        x = 1.0 + i * 2.45
        text(s, x, 5.25, 2.2, 0.5, big, size=26, color=TEAL, font=HEAD, bold=True)
        text(s, x, 5.8, 2.2, 0.6, lab, size=11.5, color=BODY)
    text(s, 8.4, 5.3, 4.0, 1.1, [[("Concentration alone is not a red flag. ", {"bold": True, "color": INK}),
                                  ("279 of the 290 buyers where Mark finds a favoured supplier are not concentrated. "
                                   "Both studies test against an expectation.", {})]], size=12.5)
    footer(s, n, "Same Prozorro data, different slices: Peter all awards, Mark competitive lots with bids.  "
                 "Peter, Study A sections 1 to 3 (reported); Mark, C16 A (reproduced)")
    notes(s, "Here are the two studies side by side. Both use the same Prozorro data, but different slices of it. "
             "Peter asks whether a buyer sends far more money to one supplier than its regional peers do. He uses every "
             "award, including direct awards, compares each buyer with neighbouring buyers in the same sector, adjusts "
             "for how much it buys, and calls a vendor favoured when it takes at least five times its peer market share. "
             "I ask who bids against whom. I use the competitive lots that had bids, link the bidders through the "
             "company register and the phone numbers and emails they give in their bids, and check what I find against "
             "AMCU's bid-rigging decisions and DASU's audit findings. "
             "Along the bottom are Peter's numbers for the whole market. The median buyer has an HHI, a standard "
             "measure of concentration, of 2,067. 39.5 percent of buyer-years are above 2,500, the line US antitrust "
             "agencies use for a highly concentrated market. The median buyer gives 35 percent of its money to its "
             "largest supplier. "
             "But concentration on its own is not a red flag. A hospital buys gas from the only pipeline; a village "
             "school buying four times a year looks concentrated by chance. My data says the same from the other side: "
             "of the 290 buyers where I find a favoured supplier, 279 are not concentrated at all. So neither of us "
             "flags a buyer for being concentrated. We flag it for being concentrated beyond what we would expect. "
             "The two studies were built independently, so where they agree, the result is stronger than either alone.")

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

    # 9 to 14 ------------------------------------------------------- Mark's models: why, how, how well
    # Figures: data/gold/model_diagnostics.txt and docs C6, C7, C5, C12, C14, C16, C18 to C21.
    slide_model_map(new())

    s = new()
    title(s, "Reading DASU's audits: the strongest model")
    text(s, 0.7, 1.22, 11.9, 0.3, "How to read the scores: precision = of what is flagged, the share that is right.  Recall (true "
         "positive rate) = of all real cases, the share found.  False positive rate = of the negatives, the share wrongly flagged.  "
         "F1 balances precision and recall.", size=11, color=MUTED, italic=True)
    why_how(s, 0.7, 1.75, 4.9, 2.6,
            "10,736 DASU audit conclusions had no usable violation code, so nobody could count what kinds of violation "
            "the auditors find.",
            "One logistic regression per violation code, on the words of the conclusion (TF-IDF). Trained on 9,264 audits "
            "before 1 October 2023, tested once on 2,038 later ones, 18 codes.")
    dot_rows(s, 0.7, 4.3, 4.9, [
        ("92.6%", "of test audits get at least one code right; 64.8% get the exact set."),
        ("Rare codes are harder:", "F1 0.690 averaged across codes, 0.838 overall."),
        ("In use:", "the dashboard version (AUC 0.984) gives 9,726 of the 10,736 a code.")], gap=0.72, size=13)
    tiles(s, 6.0, 1.75, [("0.987", "ROC AUC (0.5 = chance)", TEAL), ("0.903", "PR AUC, base rate 7.8%", TEAL),
                         ("0.838", "F1", TEAL), ("82.1%", "precision", TEAL),
                         ("85.6%", "recall = true positive rate", TEAL), ("1.6%", "false positive rate", TEAL)])
    confusion(s, 6.0, 4.05, 2461, 414, 538, 33271, "On the test set: 36,684 audit-by-code decisions, threshold 0.5")
    footer(s, n, "Sources: Mark, C6 and C20; data/gold/model_diagnostics.txt (reproduced)")
    notes(s, CASES["m_dasu"])
    slide_text_findings(new())
    slide_entities_llm(new())

    s = new()
    title(s, "Who wins a lot: price first, then familiarity")
    why_how(s, 0.7, 1.45, 4.9, 2.6,
            "Is Prozorro a price auction, or do familiar firms win regardless? And do AMCU sanctions change who wins?",
            "Logistic regression on every bid: price position, track record, firm size and number of rivals. Trained on "
            "pre-war bids, tested on 817,284 wartime bids, of which 34.6% won.")
    dot_rows(s, 0.7, 3.95, 4.9, [
        ("Price decides most awards.", "Price alone reaches 0.795."),
        ("Familiarity still counts.", "The cheapest newcomer loses about 1 time in 3, the cheapest familiar firm 5 to 7%."),
        ("Sanctions work but rarely bite.", "In a sanction window a cheapest bid wins 47.3% vs 74.7% (odds 0.76). Only "
                                            "753 bids fall in a window, so status adds nothing to prediction.")],
        gap=0.82, size=13)
    tiles(s, 6.0, 1.45, [("0.841", "ROC AUC", TEAL), ("0.731", "PR AUC, base rate 34.6%", TEAL), ("0.731", "F1", TEAL),
                         ("73.0%", "precision", TEAL), ("73.2%", "recall = true positive rate", TEAL),
                         ("14.3%", "false positive rate", TEAL)])
    hbar(s, 6.0, 3.75, 6.6, 2.75, ["Track record only", "Price only", "Price, record, size, rivals", "  plus AMCU status"],
         [0.565, 0.795, 0.841, 0.832], [MUTED, SEA, TEAL, MUTED], "ROC AUC by what the model is given")
    footer(s, n, "Sources: Mark, C16 C, C19 A, C20 (reproduced).  At 0.5: 206,890 true positives, 76,646 false positives")
    notes(s, CASES["m_winner"])

    s = new()
    title(s, "Who AMCU sanctions next: the label is the limit")
    why_how(s, 0.7, 1.45, 4.9, 2.0,
            "AMCU can open few cases a year. Can how firms bid together rank which ones it will rule against next?",
            "Logistic regression on 27 features of co-bidding pairs, 2019 to 2022; outcome: an AMCU decision in 2023 to "
            "2026. Split by firm; 3,956 test firms (17.6% later sanctioned), used once.")
    hbar(s, 0.55, 3.55, 5.2, 3.0,
         ["Logistic regression", "  with interactions", "Random forest", "Neural net 1x32", "Neural net 64-32",
          "Boosting, deep", "Boosting, shallow", "Firm size alone"],
         [0.752, 0.751, 0.762, 0.754, 0.751, 0.730, 0.662, 0.758],
         [TEAL, MUTED, MUTED, MUTED, MUTED, MUTED, MUTED, GOLD], "Seven learners, same test firms: ROC AUC")
    tiles(s, 6.0, 1.45, [("0.752", "ROC AUC", TEAL), ("0.382", "PR AUC, base rate 17.6%", TEAL), ("0.352", "F1", TEAL),
                         ("48.5%", "precision (2.8x the base)", TEAL), ("27.6%", "recall = true positive rate", TEAL),
                         ("6.3%", "false positive rate", TEAL)])
    confusion(s, 6.0, 3.75, 192, 503, 204, 3057, "Top 10% of the 3,956 test firms flagged (396 firms)")
    footer(s, n, "Sources: Mark, C12 and C20 (reproduced).  Score = a firm's highest pair score; used to rank, not as a probability")
    notes(s, CASES["m_amcu"])

    s = new()
    title(s, "Two models that failed, and the rules that replaced them")
    for i, c in enumerate(CASES["m_failed"]):
        x = 0.7 + i * 6.12
        box(s, x, 1.45, 5.81, 5.0, CARD, MSO_SHAPE.ROUNDED_RECTANGLE)
        text(s, x + 0.3, 1.6, 4.0, 0.45, c["head"], size=18, color=INK, font=HEAD, bold=True)
        tag(s, x + 4.3, 1.68, "failed", TERRA)
        text(s, x + 0.3, 2.1, 5.2, 0.5, c["why"], size=12.5, color=MUTED, italic=True)
        text(s, x + 0.3, 2.62, 5.2, 0.75, c["fail"], size=13, color=BODY)
        text(s, x + 0.3, 3.38, 5.2, 0.45, c["rule"], size=13, color=TEAL, bold=True)
        tiles(s, x + 0.3, 3.85, c["tiles"], w=1.67, h=0.78, gap=0.1, big=18, lab=9.5)
        text(s, x + 0.3, 5.62, 5.2, 0.75, c["after"], size=12, color=BODY)
    footer(s, n, "Sources: Mark, C19 D, C21, C20 (reproduced).  Both replacements were chosen after the failure, "
                 "on the same test, so they are optimistic")
    notes(s, CASES["m_failed_notes"])

    s = new()
    title(s, "Clustering: finding structure without labels")
    hbar(s, 0.55, 1.4, 6.5, 3.6,
         ["k-means, 10 groups", "NMF, 16 groups", "NMF, 14 groups (used)", "NMF, 20 groups", "NMF, 8 groups",
          "NMF, 24 groups", "NMF, 12 groups", "NMF, 10 groups"],
         [0.794, 0.684, 0.618, 0.612, 0.598, 0.572, 0.556, 0.535],
         [TEAL, MUTED, GOLD, MUTED, MUTED, MUTED, MUTED, MUTED],
         "DASU audit texts: split-half agreement (adjusted Rand index)")
    text(s, 0.7, 5.05, 6.2, 1.45, [
        [("Why: ", {"bold": True, "color": INK}), ("find kinds of violation the official codes miss. ", {}),
         ("Result: ", {"bold": True, "color": INK}),
         ("the 14-group fit found 2 groups, 10.7% of audits, that no official code covers. The structure is soft: "
          "4 groups scored 0.911 only by putting 67% of audits in one group.", {})]], size=12.5)
    for i, (head, big, body) in enumerate(CASES["m_clusters"]):
        y = 1.45 + i * 2.55
        box(s, 7.35, y, 5.28, 2.4, CARD, MSO_SHAPE.ROUNDED_RECTANGLE)
        text(s, 7.6, y + 0.12, 4.8, 0.4, head, size=15, color=INK, font=HEAD, bold=True)
        text(s, 7.6, y + 0.52, 4.8, 0.55, big, size=26, color=TEAL, font=HEAD, bold=True)
        text(s, 7.6, y + 1.1, 4.8, 1.25, body, size=12, color=BODY)
    footer(s, n, "Sources: Mark, C6, C7 (text clustering), C5 (ownership network), C14 (bid timing) (reproduced)")
    notes(s, CASES["m_clusters_notes"])

    s = new()
    title(s, "Tests and rules: a tie beats size")
    text(s, 0.7, 1.3, 11.9, 0.45, [[("Favoured suppliers. ", {"bold": True, "color": INK}),
                                    ("Poisson test against the supplier's own record elsewhere, 1% false discovery. Positive = "
                                     "DASU found 'the bid should have been rejected', on audited tenders at the same buyers or officers.", {})]],
         size=12.5)
    grid(s, 0.7, 1.85, [3.9, 1.0, 1.55, 1.25, 1.0, 0.85, 0.8, 1.58],
         ["Test", "flagged", "precision (base)", "recall (TPR)", "FPR", "F1", "lift", "TP / FP"],
         [["Favoured at a buyer (C16 B)", "251", "54.6% (39.1%)", "12.0%", "6.4%", "0.197", "1.4x", "137 / 114"],
          ["Favoured by an officer (C18 A)", "121", "54.5% (43.5%)", "17.6%", "11.3%", "0.266", "1.3x", "66 / 55"]])
    text(s, 0.7, 3.15, 11.9, 0.45, [[("Review tiers. ", {"bold": True, "color": INK}),
                                    ("150,994 recurring pairs of bidders. Positive = both firms ruled against by AMCU (base rate 1.2%).", {})]],
         size=12.5)
    grid(s, 0.7, 3.65, [3.9, 1.0, 1.55, 1.25, 1.0, 0.85, 0.8, 1.58],
         ["Rule", "flagged", "precision", "recall (TPR)", "FPR", "F1", "lift", "TP / FP"],
         [["Size alone: met on 20+ lots", "12,170", "2.1%", "", "", "", "1.7x", ""],
          ["WATCH: 10+ lots, alone together 40%+", "5,706", "3.0%", "9.6%", "3.71%", "0.046", "2.5x", "174 / 5,532"],
          ["INVESTIGATE: shared owner, phone or email", "492", "10.4%", "2.8%", "0.30%", "0.044", "8.6x", "51 / 441"],
          ["INVESTIGATE FIRST: 10+ lots and a tie", "105", "12.4%", "0.7%", "0.06%", "0.013", "10.3x", "13 / 92"]],
         strong=(3,))
    text(s, 0.7, 5.6, 11.9, 0.8, "High precision for a rare event, low recall by design: careful actors use nominee owners and "
         "separate phones. These rules say where to look first, never who is guilty.", size=14, color=TEAL, italic=True)
    footer(s, n, "Sources: Mark, C16 B, C18 A, C19 C, C20; data/gold/model_diagnostics.txt (reproduced)")
    notes(s, CASES["m_rules_notes"])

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
             f"Mark Crisci and Peter · goes with `{OUT.name}`", "",
             f"About {words:,} words, roughly {round(words / 130)} minutes at a steady pace with pauses, before questions. "
             "Each section is one slide; read it as written. The same text is in the slide notes. Sections marked [Peter] or [Matt] are theirs to say; the rest are Mark's.", "",
             "Peter's figures are as he reported them. Where we checked them in the warehouse, the slide says so. "
             "The rebuild of Peter's favoured list (slides 3 and 5) is a first pass made on 17 November and has "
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
    if "--deck" in _sys.argv:   # write the scripts for another deck, e.g. the final presentation
        OUT = _Path(_sys.argv[_sys.argv.index("--deck") + 1]).resolve()
        SCRIPT_MD, SCRIPT_DOCX = DELIV / f"{OUT.stem}_Script.md", DELIV / f"{OUT.stem}_Script.docx"
        SCRIPT_MARK_MD, SCRIPT_MARK_DOCX = DELIV / f"{OUT.stem}_Script_Mark.md", DELIV / f"{OUT.stem}_Script_Mark.docx"
    # Mark edits the deck by hand (animations on two slides, titles, footers removed). A plain run must not
    # overwrite that: it only rebuilds the script from the deck's notes. --force rebuilds from scratch.
    if OUT.exists() and "--force" not in _sys.argv:
        if "--insert-nlp" in _sys.argv:
            insert_nlp_slides()
        print(f"{OUT.name} exists and is hand-edited: not rebuilt (use --force). Script rebuilt from its notes.")
        script_from_deck()
    else:
        build()
