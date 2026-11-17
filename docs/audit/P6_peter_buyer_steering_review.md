# P6. Review of Peter's Study A (buyer steering), 17 November 2026

What this is: a check of Peter's report "Detecting Buyer Favoritism in Public Procurement" (Study A), run in the
warehouse on 17 Nov 2026 before the joint presentation (`deliverables/Buyer_Steering_Joint_Nov2026.pptx`).
Peter's figures are `reported`. The transcription of his report is `P6_checks/peter_report_transcribed.md`.
The check scripts and their raw outputs are in `P6_checks/`. That includes about 190 Snowflake query IDs:
- `check1_summary.txt` covers the first check, which was adversarially verified;
- `check2_result.json` covers the second check, on case definitions and confounds.

The confound rebuild in check 2 had no second, verifying pass: its verify step failed on a usage limit. Its figures
are tagged `inspected, first pass`.

## Verdicts

| Peter's claim | Verdict | What the data shows |
|---|---|---|
| Concentration: median HHI 2,067; 39.5% of buyers above 2,500; median top share 35% | `reported` (not rechecked) | Consistent with C16, where 279 of 290 buyers with a favoured supplier are not concentrated. Two internal inconsistencies: 208,287 vs 211,129 buyer-years, and 2018-2025 vs 2017-2025. |
| A2, disqualifying cheaper rivals: 10.35% vs 12.24%, REJECTED | Not detected on our favoured set either `reproduced`; see the caution below | On our 371 favoured pairs, the cheapest bid lost on 25.8% of favoured wins vs 24.5% (O/E 1.24, CI 0.98-1.49). DASU's "the winning bid should have been rejected" (corruptionAwarded) code appears on 54.6% (137/251) of audits vs 37.7% (1,005/2,668), p = 2.3e-7, MH OR 1.84, buyer-clustered z = 3.38, and 50.2% with the top 3 buyers removed. "Unlawful rejection" of rivals: 1.6% vs 2.4% (n.s.). Caution, from the first pass: when a cheaper rival bid, favoured winners on a rebuild of his list still won 24.17% vs 11.87% (1.70x within bidder count x period). His per-win rate can hide this. |
| A5, direct award over 200k UAH: 38.73% vs 26.16%, 1.48x, CONFIRMED | Gap reproduced; reading as a "backdoor" not supported `inspected, first pass` | Rebuilt list (P5: at least 5x the peer share in the region and CPV division, G-test, BH q < 0.05), utilities excluded: 38.52% vs 25.89%, 1.49x. The gap shrinks with tighter comparisons: 1.22x within the same buyer, 1.08x within buyer x division x period. With utilities included it reverses to 0.86x. On our list it is 0.96x within buyer. Pair level `reproduced`: 36.7% of our favoured pairs also got a 200k+ direct award from that buyer, vs 19.6% (p = 7.8e-14). Buyer level: favouring buyers do not use direct awards more (-2.5 pts, p = 0.011). |
| A3, linked losing rival: 0.1099% vs 0.0635%, 1.73x [1.03, 2.91], CONFIRMED | Holds in direction; rare, and mostly before the invasion `inspected, first pass` | Rebuilt list: 1.55x [1.41, 1.72] within period, and 1.91x on P5_all. Wartime 0.79x to 1.36x; 0 of 3,032 wartime lots on our list. Linked lots are 0.2-0.4% of favoured lots. His interval treats lots as independent, but in our favoured set 30 of 34 EDR-linked lots sit in two tenders (Олевська/АЙЕСПІ ЕНЕРДЖІ, Сосницька/ГЕЛЕКСІ ПЛЮС). National capped person-key pair rate 0.0646% matches his 0.0635%. |
| Case A: "Mykolaiv City Council Education Dept", 02142359, 82.0% direct, 45.2% to 42459279 | Partly reproduced; wrong city | See below. |
| Case B: Oliivka, 5.77% of duels linked, ~100x, "100% open tenders" | Ratio and both descriptions `contradicted`; a lead remains | See below. |

## Case A

- **The buyer.** 02142359 is Управління освіти Марганецької міської ради (Marhanets, Dnipropetrovsk region), not
  Mykolaiv. Mykolaiv's education department is 02145010: 41.0% direct in 2018-2025, nothing paid to 42459279, and its
  top vendor is the school-meals enterprise 05475854.
- **Direct share.** 84.4% of 434.6M UAH nominal in 2017-2025 was direct or negotiated (84.7% of 419.6M on contract
  amounts in 2018-2025). Peter's 82.0% `reproduced, approximately`.
- **One contract.** UA-2023-12-14-022180-a: a reporting (direct) contract for 233,175,604.01 UAH, 14 Dec 2023, the
  capital repair of Marhanets Lyceum No. 11. The supplier is ТОВ "БК ПРОФІЖИТЛОБУД" (42459279; founder and beneficiary
  Падашуля Сергій Іванович, director Албов Ростислав Дмитрович). That is 53.7% of nominal spend.
  - Peter's 177.4M implies a deflator of 1.314. There is no CPI series in the warehouse, so his real-terms figures
    cannot be reproduced exactly.
- **Concentration.** Top 2: 65.4%; top 3: 69.8%. Without the lyceum contract: 186.4M, 65.6% direct, top supplier
  23.6% (the heat supplier 40371795), HHI 852.
- **Not reported by Peter.** In June-July 2023 the same firm got three emergency direct contracts, 190.08M in total,
  from the Marhanets water utility 03340989. Its earlier record is 132 mostly small awards in 2019-2020, many from
  Dnipro housing co-ops. In 2023 it took 423.25M from the two Marhanets bodies, and it has no wins after that.
- **Oversight.**
  - DASU found a violation on the lyceum contract (risk money included in the price), corrected by a supplementary
    agreement on 18 Jan 2024. It found no violation in the grounds for buying directly.
  - DASU also found a violation on the 46.28M water-main contract (warranty term), also corrected.
  - AMCU decision 830-р (6 Nov 2025) names 42459279. Our table does not say what it covers.
- **Reading.** Wartime rules allowed emergency works to be bought directly, so the contracts may be lawful. This is a
  lead, not a finding.

## Case B

- **"Duels".** Taking duels as lots with exactly two bidders, Oliivka (04348409) has 24, and 0 are linked under the
  project's rarity cap. One is linked without the cap: two communal enterprises founded by the council itself.
- **No match to Peter's figure.** None of 12 definitions gives 5.77% or about 100x. The 5.77% denominator was not
  found.
- **The pair.** Contested lots with 2 or more bidders: 7 of 90 had ПП "ЄВРОБУД-9" (36427918) and ТОВ ВКФ "Урарту"
  (13577250), in 2020-21.
  - Rate: 7.78% vs a national 0.329%, 23.7x. Winner-loser: 3/73, 28.0x.
  - Link: the shared person is КОВАЛЬЧУК РУСЛАНА МИКОЛАЇВНА, an authorised signer at both firms but not head, founder
    or beneficiary of either.
  - Under the owner/director-only definition the count is 0.
- **Not local to Oliivka.** The pair met on 61 lots at 17 buyers, 16 of them in Zhytomyr region.
- **"100% open tenders" is contradicted.** 2,013 of 2,178 procedures in 2018-2025 (92.4%) were reporting or
  negotiation.
- **Not an outlier.** 106 of 10,096 buyers with 20 or more awarded competitive lots have a higher capped rate.
- **Addresses untested.** Registered addresses are not in the warehouse, so that part of Peter's definition cannot
  be tested. On bid addresses, no Oliivka pair shares one.

## What Peter should change before citing

1. Case A is Marhanets, not Mykolaiv. Say that one direct contract of 233.2M is more than half of the spend, and
   that the vendor is a construction firm, not a natural monopoly.
2. Case B: about 24x on contested lots, not about 100x. Drop "100% open tenders" and "duels". Describe the link as a
   shared signatory, not shared directors.
3. A5: show the within-buyer ratio and the effect of including utilities before calling direct awards the "primary
   backdoor".
4. A3: cluster the interval by tender, and report the pre-war and wartime rates separately.
5. A2: report the conditional rate (winning when undercut) next to the per-win rate. Soften "corruption relies on" to
   what the data shows.
6. Reconcile 208,287 vs 211,129 buyer-years and the 2017 vs 2018 start.

## Correction to our own figure

The C16 DASU comparison was quoted as 37.6%. Re-counted as 1,005/2,668 = 37.7%, and the deck uses 37.7%. The first
pass of check 2 got 1,004/2,667 = 37.6%, a difference of one audit.
