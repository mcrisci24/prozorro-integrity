---
title: "Reconciliation of headline estimates: paper v1 and the final presentation"
authors: "Mark Crisci"
status: "1 December 2026. For the author team. No existing file was changed; this note lists what should change."
---

# What this note does

The note does five things:

- It reconciles every headline estimate that appears in the manuscript (`manuscript_v1`) or in the final presentation (`Prozorro_Final_Presentation_v2.pptx`).
- It answers three questions:
  - why 125,817 contests became 122,321;
  - whether the 21.5-point gap is fitted;
  - when each link was observable.
- It corrects one error found while doing so: the decision key.
- It lists the exact sentences and slides that need a wording or number change.

The manuscript, verification note, figures and deck are untouched. Authorship and credit are left for the three of us to settle.

The checks ran this session. The outputs are in `data/gold/paper/`:
- `reconcile.json`;
- `same_decision_key.json`;
- `link_timing.json`;
- `decisions_to_check.csv`.

The scripts are in `analysis/studies/15_linked_records_paper/`.

**One correction found here.** The AMCU register writes the same decision under several spellings of the issuing body ("східного міжобласного тв" and "східного мтв") and sometimes puts "№" before the number. The paper keyed a decision on number, body and date, so:
- it counted 3,499 decisions where there are 2,957;
- it missed one linked pair and twelve unlinked pairs named in the same decision.

All bidder-side figures below use the corrected key: decision number with "№" and spaces removed, plus the decision date.

# 1. Reconciliation table

Snapshot dates:
- **Contests:** the bid table built 30 Nov 2026 from raw tender documents and the nightly feed (`MC_BIDV2_BIDS_V20261130C`), and the tender table extracted 17 Apr 2026.
- **The original estimate:** MacFarlane's tables, Snowflake extract of 25 Sep 2026.
- **Bidder side:** EDR of 29 Sep 2026, bid contacts of 6 Nov 2026, AMCU register load of 9 Nov 2026 (decisions to 29 Oct 2026), unless stated otherwise.

Table 1. Headline estimates, paper and presentation

| # | Estimate | Where it appears | Value | Snapshot | Sample | Numerator | Denominator | Link or comparison definition | Outcome | Source output |
|---|---|---|---|---|---|---|---|---|---|---|
| R1 | Outsider penalty, original | Slides 2, 4, 9, 11; manuscript intro, Table 3 last row | 14.6% vs 35.1%; +20.4 pts; 95% CI 18.9 to 21.6 | Extract 25 Sep 2026; gold 27 Sep 2026 | 125,817 mixed contests, Res. 1178 regime by tender creation date, open and simplified, price-only, any decision status | Not a count: fitted local-linear jump | 34,020 left and 34,150 right within h = 0.0312 | Incumbent: an active award from the buyer, any method, before publication. Contest: two lowest final bids, gap at most 0.5 log points | Cheapest bid disqualified | `papers/winning-by-favour/addtests/out/anchor.json` (run wbf_2026-09-27). Status: reported |
| R2 | Outsider penalty, rebuild | Manuscript abstract, intro, section 5.2, Table 3 | 14.8% vs 36.4%; +21.5 pts; 95% CI 20.5 to 22.6 | Bids 30 Nov 2026; tender table 17 Apr 2026 | 122,321 mixed contests published 19 Oct 2022 to 31 Dec 2025 with an award decision; 66,494 within h | Not a count: fitted local-linear jump | 33,572 left and 32,922 right within h = 0.031 | As R1, but evaluated bids only, one bid per firm, decided lots only, incumbency from the tender table plus competitive wins | Cheapest bid received an unsuccessful award | `outsider_contests.json` → `res1178.rank1_disq.h0.031`. Status: reproduced |
| R3 | Raw rates within the main bandwidth (not in the paper) | None | 15.2% vs 39.1%; raw gap 23.9 pts | As R2 | As R2, within h | 5,097 and 12,871 disqualified | 33,572 and 32,922 | As R2 | As R2 | `reconcile.json` → `raw_rates_h0031`. Status: reproduced |
| R4 | Runner-up awarded | Slide 11 and slide 4 notes (6.4% → 24.1%, +17.6); manuscript 5.2 and Table 3 (6.5% → 25.2%, +18.7) | See previous column | As R1 and R2 | As R1 and R2 | Fitted | Fitted | As R1 and R2 | Second-lowest bid awarded | `anchor.json`; `outsider_contests.json` |
| R5 | 2026 tenders | Slide 4 notes and slide 11 (18.7, 16.1 to 20.7); manuscript 5.3 (19.2, 17.1 to 21.2) | See previous column | As R1 and R2 | Jan to Sep 2026 tenders | Fitted | Fitted | As R1 and R2 | As R1 and R2 | MacFarlane addtests (reported); `outsider_contests.json` → `periods.y2026` |
| R6 | Same firm compared with itself | Slide 17 (14.4); manuscript 5.4 (16.0, 15.0 to 17.0) | See previous column | As R1 and R2 | Rebuild: 34,290 contests within 1% of the tie, 3,698 firms seen on both sides | Regression coefficient | Same | Firm fixed effects for the cheapest firm | As R2 | `numbers.json` FirmFE; `outsider_firm_fe.json` |
| R7 | Cheapest bid lost, new vs familiar, all lots | Slide 8 (34% vs 15%; notes "a third of the time"); slide 13 backup chart (33.3 vs 6.0); slide 7 notes ("5 to 7 percent") | 33.5% vs 15.2% (slide 8). The slide 13 figure comes from the winner model, not this count | Live lot table, 30 Nov 2026 | Lots 2019 to 2026 with 2+ priced bids and a recorded winner; no bandwidth; excludes price quotations | 220,511 new-cheapest lots and 165,615 familiar | Lots | "New" = no earlier win at this buyer in the lot table; no lag | Cheapest bid not awarded | `data/gold/money/closing_claims.json` (P11). Status: reproduced (30 Nov). Not used in the paper |
| R8 | Shared-owner pairs, legacy set | Slides 2, 6, 8, 12 (8.4x; 10.1% vs 1.2%); manuscript section 8 | 19 of 188 = 10.1% vs 1,843 of 150,994 = 1.22% (8.3x); with the 29 Oct load, 1,821 = 1.21% (8.4x) | EDR 29 Sep 2026; AMCU 29 Oct or 9 Nov 2026 | 150,994 pairs with 3+ shared lots, 31 Dec 2019 to 31 Dec 2022 | 19 | 188 | Exact register string shared, all roles pooled (founder, beneficiary, signatory), role words left in, at most 10 firms per string | Both firms in the register, any decision | `closing_claims.json`; `linked_rivals.json` → `legacy_188`. Status: reproduced |
| R9 | Linked pairs named in the same decision | Manuscript abstract, intro, 6.2, Table 4, section 10 | 46 of 501 = 9.18% (6.95 to 12.03) vs 506 of 150,493 = 0.34%. Stratified risk ratio 26.7 (20.0 to 35.7); crude 27.3. The manuscript has 45, 9.0%, 494, 0.33%, 26.8 and 27.4 | As above (9 Nov load) | As R8 | 46 | 501 | Any link of the five types in R10 to R13 | Both firms in one decision (normalized number + date) | `same_decision_key.json`. Status: reproduced |
| R10 | Shared owner | Table 4 | 12 of 123 same decision (9.8%), RR 29.0 (16.8 to 50.2); 14 in any decision | As R9 | As R8 | 12 | 123 | Same person, role words stripped, founder or beneficiary in both firms, name on at most 10 companies nationally | As R9 | `same_decision_key.json` |
| R11 | Shared signatory | Table 4 | 5 of 83 same decision (6.0%), RR 16.1 (6.8 to 38.0) | As R9 | As R8 | 5 | 83 | Same person, signatory (head) of both firms | As R9 | As R10 |
| R12 | Owner of one, signatory of the other | Table 4 | 11 of 131 (8.4%), RR 24.2 (13.6 to 43.0) | As R9 | As R8 | 11 | 131 | Same person, owner in one firm and signatory in the other | As R9 | As R10 |
| R13 | Shared bid contact | Table 4; slide 12 shows a different estimate (20.4% vs 1.1%) | 33 of 318 same decision (10.4%), RR 30.4 (21.8 to 42.4); 35 in any decision | Contacts 6 Nov 2026 | As R8 | 33 | 318 | Same phone or e-mail in both firms' bids on one shared tender; contacts used by more than 5 firms dropped | As R9 | As R10. Slide 12's figure is a different universe: pairs of companies from the live lot table 2020 to 2026, any decision (C17) |
| R14 | Signatory links only | Manuscript intro and 6.2 | 0 of 51 | As R9 | 51 pairs whose register links all run through a signatory (19 signatory only, 32 also owner of one), with no owner, parent or contact link | 0 both firms in any decision; 0 in the same decision | 51 | As R11 | Both named, any or same decision | `reconcile.json` → `signatory_only_51`; `same_decision_key.json` |
| R15 | Order of events | Manuscript intro, 6.3, sections 7 and 10 | 0 of 552 joint decisions on or before the pair's first joint bid; linked median 1,418 days (IQR 1,307 to 1,721). The manuscript has 539 and 1,415 | As R9 | All pairs with a joint decision | 0 | 552 | First joint bid from the pair table | First joint decision date | `link_timing.json` |
| R16 | Decisions in the register | Manuscript Table 1 and section 4 (3,499) | 2,957 distinct decisions on the corrected key | AMCU 9 Nov 2026 | All 6,989 firm-decision rows | 2,957 | | Normalized number + date | | `same_decision_key.json` → `register` |
| R17 | Firm-level screen | Manuscript Table 5 (AP 0.101, 3.5x); slide 7 shows a different model (AUC 0.752, 2.8x) | As shown | MacFarlane pipeline, F1 origin 31 Dec 2022; slide 7 from Mark's model diagnostics | 60,993 firms (paper); 3,956 test firms (slide 7) | 1,745 positives | 60,993 | | AMCU decision after the origin | `REPORT.md` (reported); `data/gold/model_diagnostics.txt` (slide 7) |

The presentation's other numbers are not in the paper and were not re-verified here:
- winner-model AUCs 0.795 and 0.841;
- DASU coder 0.987;
- 57% vs 25% and 55% vs 29% (slide 8);
- HHI and Zhytomyr 15.4% vs 3.6% (slide 5);
- the 24x, 60% and 1.73x figures (slide 12).

Their sources are recorded in `docs/audit/P11_closing_slide_claims.md`, `docs/audit/P6_peter_buyer_steering_review.md` and the C16 write-up.

# 2. Why 125,817 contests became 122,321

Both counts are mixed contests (exactly one incumbent among the two lowest bids) in the wartime-rules period. The difference comes almost entirely from one filter we added.

Table 2. Resolution 1178 mixed contests under alternative rules (rebuild data)

| Rule set | Mixed contests |
|---|---|
| Original study (reported) | 125,817 |
| Rebuild, evaluated bids, no award-decision filter | 126,418 |
| Rebuild, plus the buyer made an award decision on the lot | 122,337 |
| Rebuild, plus one bid per firm (the paper's sample) | 122,321 |
| Rebuild with every non-deleted bid instead of evaluated bids, all filters | 122,691 |

Notes: Source `reconcile.json`, queries 01c8c980-0204-4314-001b-805b020ad66e and 01c8c980-0204-461f-001b-805b020b03ee.

**Main cause: lots with no award decision.**
- Without the decision filter the rebuild finds 126,418 contests, 601 more than the original (0.5%).
- The filter removes 4,081 contests in which the buyer had not made any award decision when the data were read.
- The original sample kept those lots, and in them the cheapest bid counts as "not disqualified". That lowers the measured rate on both sides. It is consistent with the original rates (14.6% and 35.1%) sitting slightly below the rebuild's (14.8% and 36.4%).

**The remaining 601 contests** come from differences we cannot attribute one by one without the original tables:
- the original assigns the period by the tender's regime and creation date, the rebuild by publication date;
- the original drops lots flagged for implausible values, placeholder product codes, individual buyers and framework stages;
- the original takes incumbency from its award table, the rebuild from the tender table plus competitive wins;
- the original extract is of 25 September 2026, the rebuild's bids of 30 November 2026.

**The bid-status rule matters little.** Ranking every non-deleted bid instead of evaluated bids changes the sample by 370 contests (122,691 against 122,321). Bids still pending evaluation are 3,147 of 1.38 million in scope.

# 3. Is 21.5 points a fitted discontinuity or a difference between rates?

It is a fitted discontinuity.

**How it is computed.** Local linear regressions, triangular kernel, bandwidth 0.031 log points, are fitted separately on each side of a zero price gap.
- The 14.8% and 36.4% are the two fitted intercepts at zero (unrounded 14.843% and 36.389%).
- 21.5 is their difference computed before rounding (21.546).
- The rounded intercepts differ by 21.6, so 14.8, 36.4 and 21.5 are consistent only as unrounded values.

**These are not observed rates.**
- Within the bandwidth the observed shares are 15.2% (5,097 of 33,572) on the incumbent side and 39.1% (12,871 of 32,922) on the outsider side, a raw gap of 23.9 points.
- The kernel-weighted shares are 15.0% and 38.1%.
- The fitted rates are lower on the outsider side because disqualification rises with the size of the outsider's price advantage. The intercept is the rate at a tie, not the average across the band.

**The original estimate is built the same way, with two differences in reporting:**
- **Derived right-hand rate:** its 14.6% is the fitted left intercept, and its 35.1% is 14.6% plus the estimated jump, not a separately reported rate.
- **Different interval type:** its interval (18.9 to 21.6) is the robust bias-corrected interval of Calonico, Cattaneo and Titiunik, centered on the bias-corrected estimate 20.2, while the point estimate 20.4 is conventional. The conventional interval around 20.4 is 19.1 to 21.8. The rebuild reports conventional intervals.

Compared like for like (conventional with conventional), the two intervals are 19.1 to 21.8 and 20.5 to 22.6.

**Wording to use:** "at a price tie, the fitted disqualification rate is 36.4% for an outsider's bid and 14.8% for an incumbent's". Avoid "was disqualified 36.4% of the time".

# 4. When each link was observable

Table 3. Observability of each link relative to the bid and the AMCU decision

| Link | When it becomes observable | Relative to the first joint bid | Relative to the joint decision | How to describe the association |
|---|---|---|---|---|
| Shared owner, beneficial owner or signatory; owner of one and signatory of the other; shared parent company | Unknown. Seen only in the company register of 29 Sep 2026, which gives no date for when a person became founder, beneficial owner or signatory | Unknown | All 16 register-linked pairs named in a common decision were decided before 29 Sep 2026, so in every case we saw the link only after the decision | Retrospective: the pairs that are linked in the 2026 register were named together more often. Nothing here shows the link existed, or could have been seen, before the decision |
| Shared bid contact | When the bids carrying the same phone or e-mail were made public, shortly after bidding closed on that tender. We date it by the first shared tender in which the contact appears | By the first joint bid for 253 of 318 contact-linked pairs; within the 2019 to 2022 window for 308; first seen in 2023 or later for 8; undated for 2 | Before the joint decision for all 33 contact-linked same-decision pairs; at or before the first joint bid for 25 of them | Prospective for these 33: the contact was in the published bid record before the decision |

Notes: Source `link_timing.json` (queries 01c8c988-0204-4314-001b-805b020ad6e6 and 01c8c988-0204-4541-001b-805b020ab1ae). Three same-decision pairs have both a register link and a contact link. "First joint bid" is the earliest shared lot in the pair table; the contact date is the earliest date of the tender in the lot-bid table, which precedes public disclosure of the bids by the length of the bidding period.

Two consequences follow:
- The manuscript's statement that "the links were in the public record years before the regulator acted" holds for bid contacts only.
- For owners and signatories the paper should say that the association is retrospective.

A point-in-time version would need historical company-register extracts. The register's open data publishes current state only, so that is `unavailable` with the data in hand.

# 5. The zero among 51 signatory-only pairs

**The pairs:** 51 pairs whose register links all run through a shared signatory, with no shared owner, parent company or bid contact. In 19 of them the person signs for both firms; in 32 the same person signs for both and also owns one.

**The outcome tested:** both firms appear in the AMCU register load of 9 November 2026 (decisions to 29 October 2026). The test was run two ways:
- **In any decision:** 0 of 51 pairs (95% Wilson interval 0.0% to 7.0%).
- **In the same decision (corrected key):** 0 of 51.

In 7 of the 51 pairs, one of the two firms is named.

What the zero does and does not show:
- At the unlinked pairs' same-decision rate (0.34%) we would expect 0.17 such pairs, so the zero is what unlinked pairs produce.
- At the shared-owner rate (9.8%) the chance of a zero is 0.5%.
- The zero is evidence that a signatory link alone does not mark these pairs. It is not evidence that such pairs never collude: the sample is 51 pairs.

# 6. The decisions naming both firms of a linked pair

**The count.** The verification note said 62 decisions. On the corrected key it is **54 distinct decisions naming both firms of 46 linked pairs**; eight of the 62 were the same decision filed under two body spellings or number formats.

**Two different things.**
- **A decision naming both firms.** The register shows this for all 54: both firm codes appear under the same decision number and date.
- **A decision identifying the particular tender** on which we observed the pair bidding together. This is established for none of them. We have not read any decision text; the register carries no tender identifier, and the texts are not in our data.

**What we can say.** Every one of the 54 decisions is dated after the pair's first shared tender in the bid table, and every pair has at least one shared tender there. That is consistent with the decisions concerning those tenders. It does not establish it.

**How to check.** `data/gold/paper/decisions_to_check.csv` lists, for each decision:
- its number, issuing body and date;
- the two firms and their link type;
- the pair's shared tenders (Prozorro tender IDs, UA-…), with the first and last deadline.

A reader of each decision text can mark whether it cites one of those tenders. The column `decision_identifies_shared_tender` reads "not checked: decision text not read" for all 54.

# 7. Manuscript sentences that need a wording or number change

Section references are to `manuscript_v1.md`.

| Where | Current sentence (as written) | Change |
|---|---|---|
| Abstract | "the cheapest bid was disqualified in 36.4% of such contests when it came from the outsider and in 14.8% when it came from the incumbent, a gap of 21.5 percentage points (95% CI 20.5 to 22.6; 122,321 contests)" | Fitted rates at a price tie; give the estimation count (66,494 contests within the bandwidth) beside the sample count (122,321) |
| Abstract | "pairs that shared an owner or a bid contact were named together in the same bid-rigging decision ... 27 times as often as unlinked pairs (9.0% against 0.33%), and every such decision came after the pair first bid together" | 9.2% against 0.34% (corrected key). Add that owner links are observed in the 2026 register, so their association is retrospective; contact links preceded the decision |
| 1 Introduction | "the cheapest bid was disqualified 36.4% of the time when it came from the outsider and 14.8% of the time when it came from the incumbent" | "the fitted disqualification rate at a price tie is ..." |
| 1 Introduction | "found a gap of 20.4 points (18.9 to 21.6)" and "The two estimates agree within their confidence intervals." | State that 18.9 to 21.6 is a bias-corrected interval centered on 20.2; the conventional interval is 19.1 to 21.8. Explain the 125,817 vs 122,321 difference in one sentence (award-decision filter) |
| 1 Introduction | "Of the 501 pairs with any link, 9.0% were named together in a single decision, against 0.33% of the 150,493 unlinked pairs." | 9.2% (46 of 501) against 0.34% (506 of 150,493) |
| 1 Introduction | "Accounting for how often each pair met, the ratio is 26.8 (20.0 to 35.9)." | 26.7 (20.0 to 35.7) |
| 1 Introduction | "A shared signatory on its own does not: none of the 51 pairs whose links all run through a signatory was named." | Name the outcome: "in neither any decision nor the same decision (0 of 51; 95% upper bound 7.0%)" |
| 1 Introduction | "In all 539 pairs named together, the decision came after the pair first bid together, a median of almost four years later for the linked pairs." | 552 pairs; median 1,418 days |
| 1 Introduction | "Third, we show the order of events: the links were in the public record years before the regulator acted." | Restrict to bid contacts; register links are observed retrospectively |
| 4 Data, and Table 1 | "... in 3,499 decisions dated 24 April 2018 to 29 October 2026" | 2,957 decisions (corrected key) |
| 5.2 Results, and Table 3 headers | "Incumbent cheapest (%)", "Outsider cheapest (%)" | "Fitted rate at the tie, incumbent cheapest (%)" (and outsider). Add the raw shares within the bandwidth (15.2%, 39.1%) in a note. Mark the original row's interval as bias-corrected |
| 6.1 Design | "whether they appear in the same decision, defined by the decision's number, issuing body and date" | "defined by the decision number (without "№" and spaces) and date, because the register spells the issuing body several ways" |
| 6.2 Results | "Among unlinked pairs ... in the same decision in 0.33%. Among linked pairs the rates are 10.2% and 9.0%." | 0.34%; 10.2% and 9.2% |
| 6.2 Results | "494 of the 1,792 such pairs were named together" and "45 of 51" | 506 of 1,792; 46 of 51 |
| 6.2 Table 4 and Figure 2 | Same-decision counts and ratios | Regenerate from `same_decision_key.json`: any link 46 (26.7); owner 12 (29.0); owner-signatory 11 (24.2); signatory 5 (16.1); parent 2 (65.5); contact 33 (30.4); contact only 30 of 306 (crude 29.2); no link 506; all pairs 552 |
| 6.2 Results | "Of the 51 pairs ... none was named." | State both outcomes and the 7 pairs with one firm named |
| 6.2 Results | "(crude 27.4 for any link and the same decision, stratified 26.8)" | crude 27.3, stratified 26.7 |
| 6.3 | "All 539 pairs named in a common decision were named after their first joint bid" | 552 |
| 6.3 | "For the 45 linked pairs the median gap ... is 1,415 days (interquartile range 1,305 to 1,736)" | 46 pairs; 1,418 days (1,307 to 1,721) |
| 6.3 | "For the 32 contact-linked pairs named together, the shared contact appeared in a bid before the decision in every case." | 33 pairs; add "25 of them by their first joint bid" |
| 6.3 | "The links were in the public record long before the regulator acted." | Contacts only; register links retrospective (section 4 of this note) |
| 6.3 (new sentence) | | 54 decisions name both firms of a linked pair; none has been checked for the tender it concerns |
| 7 | "Section 6 showed that linked pairs were linked years before the AMCU named them." | "contact-linked pairs gave the same contact details years before the AMCU named them" |
| 8 Robustness | "Pairs linked only by a bid contact are named in the same decision at 9.5% (29 of 306)" | 9.8% (30 of 306); register-only stays 7.1% (13 of 183) |
| 10 Discussion | "at about 27 times the rate of other recurring rivals" | Keep 27 (26.7); add "retrospectively for register links" |
| 10 Discussion | "The links were visible years before the decisions, which is the practical point: a reviewer could have started from them." | Contacts only |
| Appendix A | Query identifiers for the same-decision test | Add the corrected-key queries (`same_decision_key.json`) |

# 8. Presentation slides that need a wording or number change

File: `deliverables/Prozorro_Final_Presentation_v2.pptx`. Slides 10 to 19 are hidden backup. Presenter credits on the slides are left as they are.

| Slide | Current wording or number | Change |
|---|---|---|
| 2 (shown) | "the narrowly cheapest outsider was disqualified 35.1% of the time, against 14.6% for a firm the buyer knew" | Fitted rates at a price tie. Either keep the original's 35.1% and 14.6% labeled as such, or use the rebuild's 36.4% and 14.8%; do not mix them with the paper |
| 2 (shown) | "Rival bidders that share an owner: AMCU later named both firms in bid-rigging decisions 8.4 times as often (10.1% vs 1.2%)." | The 188 set pools owners and signatories; it is 8.3x on the current register. Prefer the paper's measure: linked rivals named in the same decision 9.2% vs 0.34%. "Later" holds for decisions after the first joint bid, but owner links were observed in 2026: say the association is retrospective |
| 4 (shown) | "125,817 close contests under wartime rules"; chart 0.146 / 0.351 | Label 14.6% and 35.1% as fitted rates at the tie. If the paper's rebuild is used, 122,321 and 0.148 / 0.364 |
| 4 notes, and 11 | "confidence interval 18.9 to 21.6" | Bias-corrected interval (center 20.2). Conventional 19.1 to 21.8 |
| 4 notes | "Our first finding, and a causal one" | The design identifies how the buyer treats the narrowly cheapest bid by who submitted it. It does not show that outsider status causes rejection for a reason other than the relationship. Suggest "a design-based comparison" |
| 4 notes, and 11 | "we wrote down a prediction before parsing any 2026 tender" | Keep only if a dated record exists (collaboration agreement 3.4(b)); otherwise "the gap held in 2026 tenders" |
| 4 notes, and 11 | "runner-up awards rise from 6.4 to 24.1 percent" (+17.6) | Original figures; the rebuild gives 6.5% → 25.2% (+18.7). Pick one source |
| 6 (shown) | "share a registered owner ... 8.4 times as often: 10.1% against 1.2%"; "188 such pairs" | As slide 2. Say "share an owner or signatory name in the 2026 register" and give the snapshot. The paper separates the link types, and a signatory alone shows 0 of 51 |
| 6 notes | "AMCU later named both firms 8.4 times as often" | Retrospective for register links; contact links were visible first |
| 8 (shown) | "34% vs 15% ... cheapest bid lost when the buyer had never awarded the firm a contract (2019-2026)" | A different measure from slide 4 (all lots, no bandwidth, price quotations excluded, final prices, no lag). Say so on the slide, or drop it to avoid two outsider figures on screen |
| 8 (shown) | "8.4x ... (10.1% vs 1.2%)" | As slide 2 |
| 9 (shown) | "the narrowly cheapest outsider was disqualified 35.1% of the time, against 14.6% for an incumbent" | As slide 2 |
| 9 (shown) | "Shared ownership among competing bidders gives investigators another concrete reason to examine a tender." | "Shared owners or contact details among competing bidders ..."; contacts are the part visible before enforcement |
| 12 (backup) | "8.4x"; "20.4% sharing a phone or email: both sanctioned (vs 1.1%)" | 20.4% is a different universe from the paper's contact link: pairs of companies from the live lot table 2020 to 2026, both named in any decision. The paper's contact link within the recurring-pair universe gives 11.0% any decision and 10.4% the same decision |
| 13 (backup) chart, and 7 notes | "Newcomer 33.3 / Familiar firm 6.0"; "a familiar firm only 5 to 7 percent" | A third definition (winner model). Reconcile with slides 4 and 8, or label it as the model's prediction rather than an observed rate |
| 17 (backup) | "Firm fixed effects: the same company is penalized 14.4 pp" | Original (reported); the rebuild gives 16.0 within 1% of the tie |
| 17 (backup) | "DASU and AMCU do not treat them as unlawful" | The original data have the AMCU upholding about 43% to 46% of complaints from rejected cheapest bidders, outsiders and incumbents alike. "Do not treat them as unlawful" overstates; suggest "do not treat outsiders' rejections as unlawful more often than incumbents'" |
| 17 (backup) | "17.0 of the 20.4 pp"; "drops 16.4 pp"; "Lots fail 4.1 pp"; "median 6.1% more; about UAH 3.3 bn" | Original figures, reported and not reproduced. Label them as such if they stay |

# 9. Not changed, and left to the authors

- No manuscript, figure, verification-note or slide file was modified.
- Authorship, author order and credit (including presenter credits on the slides) are for Mark, Matt and Peter to settle.
- The three new outputs from this check (the corrected decision key, the link timing and the decision checklist) are ready to feed a v2 manuscript in a new folder once the wording above is agreed.
