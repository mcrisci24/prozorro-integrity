---
title: "Verification note for manuscript v1: Familiar Winners and Linked Rivals"
authors: "Mark Crisci"
status: "1 December 2026. Companion to manuscript_v1.docx. For the author team."
---

# How to read this note

Each headline number in the manuscript is listed with the output that produced it, the script, the warehouse query that ran, and its status.

- `reproduced`: we ran the code this session and got the number.
- `reported`: the number comes from another study's outputs and we did not re-run it.
- `inspected`: we read the source text or code.

All new warehouse objects are versioned tables in the development schema (`PROZORRO.DEV.MC_PAPER_*_V20261201`). No shared object was modified. All output files are in `data/gold/paper/`.

# 1. Scope decision

Mark confirmed in chat on 1 December 2026: one paper combining the two studies.

| Study | Original author | Source | Status |
|---|---|---|---|
| *Catching Cartels Before the Regulator Does* (recurring rivals, screening, ownership test) | Mark (first author) | Agreed 30 Sep 2026; recorded in `docs/PROJECT_STATE.md` section 1 and in the draft collaboration agreement, recital B and section 3.1 | `inspected` |
| *Winning by Favour* (outsider penalty) | MacFarlane | Paper inventory of 29 Sep 2026 (`meetings/Prozorro_Papers_Inventory.pdf`) | `inspected` |

The buyer-concentration study is not used in the analysis (see item U1).

No prose from MacFarlane's drafts was used, at Mark's request. His code and output files were read only to:
- establish the definitions of the close-contest design;
- report the original estimate.

# 2. Headline claims

| # | Claim in the manuscript | Value | Source output | Script and query | Status |
|---|---|---|---|---|---|
| C1 | Cheapest bid disqualified when the outsider vs the incumbent is narrowly cheapest, Res. 1178 period | 36.4% vs 14.8%, +21.5 pts (20.5 to 22.6) | `outsider_contests.json` → `res1178.rank1_disq.h0.031` | `outsider_contests.py`; build 01c8c964-0204-4314-001b-805b020ad616, pull 01c8c964-0204-45bf-001b-805b020ae55a | `reproduced` |
| C2 | Number of mixed contests (decided), Res. 1178 period | 122,321 contests, 12,862 buyers | `outsider_contests.json` → `flow` | flow query 01c8c964-0204-3c63-001b-805b020a7d86 | `reproduced` |
| C3 | Contests within the 3.1% bandwidth | 33,572 left, 32,922 right; 10,527 buyers | `res1178.rank1_disq.h0.031` | as C1 | `reproduced` |
| C4 | Original estimate | +20.4 pts (18.9 to 21.6); 14.6% vs 35.1%; 125,817 contests; h = 0.0312 | MacFarlane, `papers/winning-by-favour/addtests/out/anchor.json` (run wbf_2026-09-27) | MacFarlane's frozen code, `src/favour` | `reported` |
| C5 | Within-firm gap (firm fixed effects, within 1%) | +16.0 pts (15.0 to 17.0); 34,290 contests, 3,698 firms; simple gap in the same window 22.7 | `outsider_firm_fe.json` | `outsider_firm_fe.py`, query id in the json | `reproduced` |
| C6 | Within-buyer gap | +21.8 pts (20.8 to 22.8) | `outsider_firm_fe.json` | as C5 | `reproduced` |
| C7 | Outsiders with 100+ earlier awards elsewhere / with none | +21.3 (20.1 to 22.6) / +23.0 (18.0 to 28.1) | `by_outsider_experience` | as C1 | `reproduced` |
| C8 | Experience placebo | +2.4 (−0.9 to 5.7) | `experience_placebo` | as C1 | `reproduced` |
| C9 | 2026 tenders | +19.2 (17.1 to 21.2) | `periods.y2026` | as C1 | `reproduced` |
| C10 | Sealed-bid running variable, 2025 / 2026 | +14.8 (10.9 to 18.7) / +10.3 (6.5 to 14.1) | `sealed_running_variable` | as C1 | `reproduced` |
| C11 | Placebo cutoffs ±4%, ±6% | −1.9 to +0.4, all covering zero | `placebo_cutoffs` | as C1 | `reproduced` |
| C12 | Density count within 0.5% | 20,229 vs 20,152 | `density_0.5pct` | as C1 | `reproduced` (simple count, not a formal test) |
| C13 | Runner-up awarded | 6.5% vs 25.2%, +18.7 | `res1178.runner_up_awarded` | as C1 | `reproduced` |
| C14 | Complaints to the AMCU and upheld rates | rank-1 complaint 1.7% → 5.7%; upheld 42.8%, difference +3.3 (SE 3.3) | MacFarlane `numbers.json` (AmcuLeft/Right, UpheldBase/Diff) | not re-run | `reported` |
| C15 | Recurring pairs, universe | 150,994 pairs, 3+ shared lots, 31 Dec 2019 to 31 Dec 2022 | `MC_COBID_RINGS_V20261029`; key check 150,994 = 150,994 | `linked_rivals.py`, build 01c8c962-0204-3c63-001b-805b020a7d6e | `reproduced` |
| C16 | Linked pairs named in the same decision vs unlinked | 45/501 = 9.0% vs 494/150,493 = 0.33% | `linked_rivals.json` → `groups` | query 01c8c963-0204-3c63-001b-805b020a7d72 and baseline 01c8c963-0204-45e0-001b-805b020af336 | `reproduced` |
| C17 | Mantel-Haenszel risk ratio, any link, same decision / any decision | 26.8 (20.0 to 35.9) / 8.4 (6.5 to 10.9); crude 27.4 / 8.5 | `strata` | strata query 01c8c963-0204-461f-001b-805b020b0382 | `reproduced` |
| C18 | Shared owner / signatory / owner-signatory / parent / contact, same decision | 12/123, 5/83, 11/131, 2/9, 32/318 | `groups` | as C16 | `reproduced` |
| C19 | Signatory-only pairs never named | 0 of 51 (19 signatory alone + 32 signatory and owner-signatory) | `overlap` | overlap query 01c8c963-0204-45e0-001b-805b020af33a | `reproduced` |
| C20 | Every joint decision after the first joint bid; linked median 1,415 days (IQR 1,305 to 1,736) | 539 of 539 | `timing`; `supporting_counts.json` | 01c8c963-0204-461f-001b-805b020b0386; 01c8c969-0204-3c63-001b-805b020a7d92 | `reproduced` |
| C21 | Contact visible before the decision | 32 of 32 | `timing` | as C20 | `reproduced` |
| C22 | Legacy 188-pair set | 19 any decision (10.1%), 17 same decision | `legacy_188` | 01c8c963-0204-461f-001b-805b020b038a | `reproduced` |
| C23 | Pairs that include a sole trader | 59,830 | `supporting_counts.json` | 01c8c969-0204-4314-001b-805b020ad61e | `reproduced` |
| C24 | Screen: best model AP at the 2022 origin | 0.1012 (0.0904 to 0.1148), 3.5x; 60,993 firms; base rate 2.89% | MacFarlane `papers/cartel-screening/results/REPORT.md` | pipeline, not re-run | `reported` |
| C25 | Screen audit: population, arithmetic, rebuilt labels | 60,998 vs 60,993; 756 identities, 0 failures; positives 1,745 to 1,764 | `docs/cartel/FINDINGS_SUMMARY.md` findings 6, 7, 11 (C1, C4) | earlier sessions; exact-screen query 01c79582-… | `reproduced` (Oct 2026) |
| C26 | Ownership enrichment of the ranking, never-sanctioned firms | cap 50: 6.00 to 6.60; cap 20: 6.09 to 7.26; cap 10: 2.24 to 3.17 (five main models) | `data/gold/national_cap_results.csv` | `national_cap_test.py` (C2 Result 3) | `reproduced` (Oct 2026) |
| C27 | Classic screens | lift 0.87 to 1.23; low-dispersion 1.04 / 1.00; ten-minute 0.87 / 0.90 | pipeline table T6 as read in C4 section 7 | | `reported` (values read from the pipeline's own table) |
| C28 | Firm scores on pairs | ROC AUC 0.573 | C4 section 3 | | `reproduced` (Oct 2026) |
| C29 | No price consequence | decile 1 0.9967, decile 10 0.9741; Spearman +0.333, p = 0.35 | FINDINGS_SUMMARY finding 14 | 2,340 s warehouse run | `reproduced` (Oct 2026) |
| C30 | AMCU decisions: 199 in 2022 vs 662 in 2021 | | FINDINGS_SUMMARY finding 10 | | `reproduced` (Oct 2026, on the earlier register build) |
| C31 | Data coverage counts in Table 1 | bids 6,154,661 / tenders 2,744,877; tender table 28,753,062 / 27,028,363; EDR 6,262,548 rows / 1,831,389 firms; AMCU 6,989 / 4,944 / 3,499 | `supporting_counts.json` | queries in the json | `reproduced` |

# 3. External sources and legal statements

| Source | What we rely on | How verified |
|---|---|---|
| Law No. 922-VIII, art. 17(1)(4) | Mandatory rejection of a bidder held liable within the last three years under art. 6(2)(4) / 50(1) of the competition law | Official text on zakon.rada.gov.ua (redaction of 24 Aug 2026), read this session |
| Law No. 922-VIII, art. 29(9) to (11) | Buyer examines the best-ranked bid within 5 working days (extendable to 20); if rejected, examines the next | As above |
| Law No. 922-VIII, art. 1 item 35 | Definition of the authorized person | As above |
| Resolution No. 1178 | Same three-year AMCU ground | Official text (redaction of 29 Oct 2026), read this session |
| Resolution No. 1178 | Applied from 19 Oct 2022 | Ministry of Economy statement found by search; the official text itself was not checked for an entry-into-force clause |
| OECD (2025) | AMCU told the peer review that 99% of cartel investigations are bid rigging handled by regional offices | Search snippet of the OECD report's chapter; the full chapter was not opened |
| Journal references | Bibliographic details (journal, volume, pages, DOI) | Checked this session against publisher or RePEc listings |
| Journal references | Characterizations of findings | Taken from abstracts; full texts not read (Szucs 2024 from abstract) |
| Kovalchuk, Kenny and Snyder (2019) | Title and number | CGD Working Paper 511, checked |

# 4. Discrepancies found and how they were resolved

1. **Outsider penalty: the slide and console figure versus the paper.**
   - Final deck: 35.1% vs 14.6% (MacFarlane's estimate). Console and P11: 33.5% vs 15.2%, all contested lots 2019 to 2026, from the lot table that drops price quotations and uses tender dates with no lag.
   - The paper uses its own close-contest rebuild: 36.4% vs 14.8%, with the original 35.1% vs 14.6% reported beside it.
   - The 33.5% vs 15.2% figure is a different quantity (all lots, no bandwidth) and is superseded for publication.
2. **Shared-owner pairs: 8.4x on the slide versus the paper.**
   - The 188-pair set pooled founders, beneficial owners and signatories under an exact-name match with role words left in.
   - The paper separates the link types and finds the signatory link alone carries nothing (0 of 51).
   - The register load moved from 29 Oct to 9 Nov 2026 (base rate 1.21% to 1.22%; 8.4x becomes 8.3x for the legacy set).
   - The paper freezes the 9 Nov load and reports same-decision rates, which the slide did not.
3. **"Both firms named" versus "named for the same tender".** The register has no tender identifiers. The paper claims the same decision, not the same tender.
4. **Within-firm share.** An early draft said "three quarters of the gap survives". The correct comparison is 16.0 of 22.7 within the same 1% window, about 70%. Corrected before the build.
5. **Register-only same-decision rate.** An early draft said 9% to 10%. The correct figure is 7.1% (13 of 183). Corrected.

# 5. Unresolved items that need an author's judgment

1. **U1. Authors and credit.** The collaboration agreement (draft of 24 Nov 2026) makes Crisci first and MacFarlane second, with other authors to be agreed. To decide:
   - whether the buyer-concentration study's author is credited or invited, even though this paper does not use that work;
   - whether other project members are credited (the typology and annotation contributors, and the co-authors of *Displaced, Not Diminished*);
   - the CRediT roles, which are a draft in the manuscript.
2. **U2. Target journal.** No journal is documented for the combined paper. MacFarlane's plan lists JEEA / AEJ: Applied / J. Law & Economics for the outsider paper and IJIO / JRSS A / JLEO for the screening paper. The manuscript uses a neutral author-date format.
3. **U3. MacFarlane's numbers that we did not reproduce:**
   - the original estimate (C4);
   - the complaint figures (C14);
   - the screening metrics (C24, C27).

   Keep them as `reported` with attribution, re-run them, or drop C14.
4. **U4. Name cap for the screen's ownership test.** The pair analysis uses 10 companies per name; the screen's test is reported at 10, 20 and 50 and moves from about 2.5x to about 6x. Decide which cap is primary and say why.
5. **U5. Register freeze.** The AMCU refresh from this machine is blocked (data.gov.ua returns 403). The paper freezes the 9 Nov 2026 load. Decide whether to refresh before submission.
6. **U6. Pre-invasion estimate.** It is reported as descriptive because of sorting. Decide whether to keep it in the main text.
7. **U7. Pre-registration wording.** The manuscript does not describe either study as pre-registered (agreement section 3.4(b)). Keep it that way unless a dated record is deposited.
8. **U8. Decision texts.** Tying decisions to tenders needs the AMCU decision texts. Decide whether to collect them for the 62 decisions involving linked pairs before submission.
9. **U9. Legal characterization of related bidders.** Whether related firms bidding in the same tender breach Ukrainian competition law is left open in the text. A Ukrainian lawyer should check section 6.4 and section 2.
10. **U10. Data sharing.** The analysis uses public data, but the EDR person names and bid contacts are personal data. Decide what to deposit:
    - aggregated outputs only;
    - or hashed pair links.
11. **U11. Effective date of Resolution 1178.** 19 October 2022 is taken from a Ministry of Economy statement and the original study's configuration. The resolution's own entry-into-force clause has not been checked.
