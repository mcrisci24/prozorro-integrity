# C16. Buyers, favouritism and subcontracting: the 5 November meeting, done

`reproduced`, 2026-11-05. Warehouse table `PROZORRO.DEV.MC_LOT_BIDS_V20261105` built by `analysis/pipeline/warehouse/build_lot_bids.py` (query `01c8379d`, 2,817s): 5,467,933 bids on 2,430,896 tenders from 31,832 buyers, tenders ending 2019-12-31 to 2026-04-17. Analyses: `analysis/studies/7_buyers_officers_contacts/buyer_favouritism.py`, `subcontract_links.py`. Outputs in `data/gold/` (`buyer_*.csv`, `buyer_favouritism.txt`, `subcontract_links.*`).

The meeting asked four things: which buyers award to the 188 pairs; whether a buyer favours the same supplier beyond what you would expect (the professor's contracting-officer idea); whether big winners pass work to the small firms they beat (Peter's point, needing data we did not have); and whether a model can predict the winner from track record rather than price. All four are answered below, plus the professor's plain spread-of-awards distribution in section F (added 6 November).

**Level of analysis.** The buyer (the government body or state company), never the individual officer. Contact names are in the raw data and were deliberately not copied (project rule 8).

## A data trap found on the way: masked tenders

Under martial law Prozorro hides sensitive tenders by overwriting names and codes with zeros. In this window that is **43,497 pre-invasion tenders (4.6%) and 451 since**, so Prozorro evidently masked older tenders after the invasion. Zeros match zeros: before this was caught, "winner names a rival as subcontractor" read 789 lots, and after it, 62. Every analysis now reads `DEV.MC_V_LOT_BIDS_UNMASKED`, which drops any tender with a masked buyer, bidder or winner. The masked tenders are a further selected, unobservable sample (rule 3).

## A. Which buyers award to the 188 pairs

|                                          | 2020-2022   | 2023 onwards |
|------------------------------------------|-------------|--------------|
| buyers that awarded a lot to a pair firm | 2,893       | 1,977        |
| lots awarded to pair firms               | 10,203      | 8,159        |
| lots where **both** firms of a pair bid  | **1,697**   | **30**       |
| ... and one of the two won               | 1,074 (63%) | 15           |

The median lot won by a pair firm is 114,000 UAH (13 lots above 1 billion UAH dominate any value total, so totals are not quoted).

- **Spread out, not a few buyers.** The top 10 buyers hold only 10% of the lots where a pair bid together.
- **Concentrated by region.** Zhytomyr region has 15.4% of those lots against 3.6% of all lots, **4.3x** its normal weight. Donetsk 2.0x, Dnipropetrovsk 1.4x. Lviv, Poltava, Mykolaiv and Vinnytsia are well under their weight.
- **For some small buyers it is most of their business.** A Zhytomyr district property department (12 of 16 lots), Bronyky village council (12 of 20), Horodnia city council in Chernihiv region (11 of 14), a state penitentiary enterprise in Kirovohrad region (7 of 7).
- **After 2022 the pairs almost stopped bidding together** (1,697 lots to 30), while their firms kept winning alone (8,159 lots). Part of this is selection: the pairs were found in 2020-2022 data. AMCU decisions and wartime procedure changes are other candidates; not tested.

## B. Favouritism beyond what you would expect

Baseline: the same supplier at every other buyer, adjusted for how many bidders each lot had (a firm that wins one in two everywhere is not favoured for winning one in two here). A relationship is "favoured" at 2x its expected wins with a false-discovery rate under 1%.

- 39,582 buyer-supplier relationships with 10+ competitive bids both here and elsewhere.
- **371 favoured (0.9%), at 291 buyers.** Largest: three Kyiv district education departments, Khmelnytskyi and Rivne nuclear plants, Ukrposhta, a National Guard supply base, a Vinnytsia municipal non-profit enterprise.
- **AMCU does not line up**: firms AMCU found guilty are favoured no more often (0.9% vs 0.9%, p = 0.71). Pair firms 1.8% vs 0.9%, p = 0.14, not significant. `contradicted` as a bid-rigging signal.
- **DASU does line up.** Favouritism is the buyer's behaviour and DASU audits buyers. At the same buyers, tenders won by the favoured supplier were audited more often (**6.31% vs 4.14%**, p = 3e-15), and when an audit carried violation codes, DASU recorded a violation in choosing the winner (`corruptionAwarded`) in **54.6% vs 37.6%** (137/251 vs 1,004/2,667, p = 2e-7). That is **1.45x**. The audit rate may be partly mechanical (DASU's risk indicators can flag repeat winners); the conditional finding rate is the stronger evidence.

## C. Cheapest or familiar?

Every competitive bid on a lot where all bidders had a price, by whether it was the lowest and how often the bidder had already won from this buyer.

| win rate              | newcomer  | 1-2 earlier wins | 3-9   | 10+   |
|-----------------------|-----------|------------------|-------|-------|
| lowest price, pre-war | **68.6%** | 92.7%            | 95.5% | 94.8% |
| lowest price, wartime | **66.8%** | 84.5%            | 86.5% | 89.9% |
| not lowest, pre-war   | 7.7%      | 20.8%            | 20.2% | 14.3% |
| not lowest, wartime   | 12.2%     | 19.2%            | 19.5% | 16.4% |

- **Price decides most awards.** A winner model trained before the invasion and tested on wartime lots: price position alone AUC 0.795, track record alone 0.565, both plus size and crowding 0.841.
- **But a cheapest newcomer loses about one time in three** (31%), against 5 to 7% for a cheapest firm the buyer already knows (pre-war). This matches a teammate's 35% vs 14% outsider-disqualification figure. It is not evidence of corruption by itself: newcomers more often fail on paperwork, and officials prefer firms they know (the professor's point). It is a cost to competition either way.
- **Wartime:** the cheapest known firm wins less often (95% to 87%) and a non-cheapest newcomer wins more often (7.7% to 12.2%). Price matters a little less in wartime.

## D. Does the winner name a losing bidder as its subcontractor?

The data exists: each bid's `subcontractingDetails` field, where bidders declare planned subcontractors. The OECD lists "the winning bidder subcontracts work to unsuccessful bidders" as a bid-rigging warning sign, because it is how a cover bidder is paid.

- 1,178,112 winning bids on contested lots; **1.4%** declare a planned subcontractor (1.8% pre-war, 1.1% wartime). In a sample of 200 declarations, 70% name no one specific ("will be engaged", "up to 20%").
- **62 lots** where the winner names a rival from the same lot (15 by EDRPOU code).
- **Zero** among the 1,089 lots a pair firm won against its partner.
- `unavailable`: actual subcontracting after the award. Prozorro records only what is declared at bid time, so Peter's middleman pattern cannot be measured with public data. That gap is itself the recommendation.

## E. Sanctioned firms winning inside their exclusion window

`analysis/studies/7_buyers_officers_contacts/exclusion_window.py`. Article 17 makes an AMCU finding in the previous three years a ground for refusing a bidder. With bids now running to April 2026, the test for recommendation 2 is possible: **221 sanctioned firms won 1,700 lots within three years after one of their own decisions** (183 + 681 lots in open procedures before and during the war, 679 + 157 in simplified ones). Most AMCU decisions are from 2024-2026, so most windows have only just opened and this is a floor. Not every such win is a breach: since 2020 a firm can show it has "self-cleaned", and simplified purchases do not apply the full grounds. The list is for checking, not a list of violations.

## F. How spread out is each buyer's business? (the professor's distribution)

`reproduced`, 2026-11-06. `analysis/studies/7_buyers_officers_contacts/buyer_spread.py` (queries `01c838da-0203-dfad` 7.2s and `01c838da-0203-dfe6` 3.1s; outputs `data/gold/buyer_spread.csv`, `buyer_spread.txt`). Added after the first pass: section B answers "beyond what you would expect", but the professor also asked for the plain distribution, from every contract to a different firm through to every contract to one firm. Buyers with 20+ awarded contested lots (2+ bidders).

| contested lots                          | pre-war | wartime | all years     |
|-----------------------------------------|---------|---------|---------------|
| buyers                                  | 5,463   | 6,774   | 10,096        |
| median top-supplier share               | 12.9%   | 11.9%   | **11.5%**     |
| buyers whose top supplier holds 50%+    | 100     | 58      | **81 (0.8%)** |
| ... 75%+                                | 9       | 3       | 5             |
| different winners per 100 lots (median) | 62.5    | 62.3    | 61.5          |

- **Most buyers spread their business.** 89.9% of buyers give their top supplier under a quarter of their contested lots. With single-bidder lots included, 297 of 13,796 buyers give half or more to one firm (winners per 100 lots fall from 56 pre-war to 49 in wartime), but a lot nobody else bid on is not a choice the buyer made.
- **Concentration is mostly small markets.** Median top share 36.8% where 6-20 different firms ever bid at the buyer, 15.4% at 21-100, 8.3% over 100; rank correlation -0.67.
- **Concentrated is not favoured.** The section B test flags the top supplier at 11 of the 73 concentrated buyers where it can be judged; 279 of the 290 buyers with a favoured supplier are not concentrated. The raw distribution mostly finds small markets; the test against the supplier's record elsewhere is what finds favouritism, which is why recommendation 6 uses the test and not the raw share.
- **DASU.** Among audits with codes, a contested tender won by the buyer's top supplier more often carries `corruptionAwarded` (C7: a bid that by law should have been rejected was not) than a tender the same buyers gave to anyone else: 45.9% vs 39.0% at spread buyers (p = 6e-8), 51.5% vs 44.8% in the middle band (p = 0.03), 56.5% vs 47.6% at concentrated buyers (88 audits, p = 0.52). Mantel-Haenszel across the bands: odds ratio 1.32, p = 3e-9. Concentrated vs spread buyers as groups: 52.3% vs 39.7% (p = 0.02), a comparison across different buyers, so weaker.

## What this adds to the recommendations

1.  **Recommendation 1 gets the professor's stronger form:** a shared owner between two bidders on the same lot triggers a review automatically (1 in 10 vs 1 in 83).
2.  **New: a favouritism indicator for DASU.** Flag a supplier that wins at least twice as often at one buyer as it does elsewhere. When DASU audits such a tender, it finds a violation in choosing the winner 1.45x as often.
3.  **New: subcontracting transparency and a confidential report route.** Require bidders to name subcontractors with their EDRPOU, record actual subcontracts after award in the contract record, and flag automatically when the winner pays a firm that bid against it. For small firms, add a "middleman" report type to the channels that already exist (NAZK's anonymous whistleblower portal since September 2023; AMCU's leniency programme with anonymous preliminary consultations), tied to the Prozorro tender ID.
4.  **Regional focus for AMCU's proactive screen:** Zhytomyr region carries 4.3x its share of staged lots.

## Limits

Masked tenders are excluded and cannot be seen. A favoured relationship can be legitimate (a framework agreement, the only local supplier of a specialist good). "Earlier wins" uses tender dates, and same-day tenders can leak slightly. The subcontract match on names excludes cases where the rival's name is part of the winner's own name; the 15 code matches are the certain ones.

------------------------------------------------------------------------

© 2026 Mark Crisci. All rights reserved. Proprietary and confidential: no part of this work, including its methods, may be copied, distributed, presented or used without written permission.
