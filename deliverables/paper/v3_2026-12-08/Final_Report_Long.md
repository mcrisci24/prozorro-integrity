---
title: "Who Steers Public Money: Favoritism and Staged Competition in Ukraine's Public Procurement, 2020–2026"
authors: "Mark Crisci, Matthew R. MacFarlane and Yu-Hsin Yeh"
status: "Working paper, 8 December 2026"
paragraphs: "indented"
---

# Abstract

Drawing on Prozorro bid records, buyers' full award histories, the state company register, the contact details bidders file, and the decisions of Ukraine's competition and audit authorities, this paper considers whether Ukraine's public procurement is as competitive as its published bid sheets suggest. While much attention has been paid to Prozorro's transparency, far less has been devoted to what its records reveal once they are linked to one another. Price, we find, usually decides: a model trained on bids placed before the full-scale invasion and tested on wartime bids predicts the winner from price position alone with a ROC AUC of 0.795. Yet the exceptions are systematic. In close wartime contests between a buyer's incumbent supplier and an outsider, the narrowly cheapest outsider was disqualified 35.1 percent of the time, against 14.6 percent for an incumbent, a gap of 20.4 percentage points (95% CI 18.9 to 21.6) across 125,817 contests; our independent rebuild gives 36.4 against 14.8 percent (21.5 points, 20.5 to 22.6), and 16.0 points when the same firm is compared with itself. Local authorities concentrate their spending on one supplier well beyond their regional peers, and where the state auditor examined tenders won by a favored supplier, it recorded a violation in the choice of winner in 54.6 percent of audits, against 37.7 percent at the same buyers otherwise. On the bidders' side, among 150,994 pairs of firms that met on the same lot at least three times in 2020 to 2022, the 188 pairs sharing a registered owner had both firms named in the Antimonopoly Committee's bid-rigging decisions 8.4 times as often as other recurring pairs (10.1 against 1.2 percent). Pairs that share an owner or a bid contact were named together in the same decision in 9.2 percent of cases, against 0.34 percent of unlinked pairs, and the shared contacts sat in published bids before every such decision. None of these results measures how much corruption there is. Indeed, if the linked records cannot tell us how much is lost, they can tell us where award decisions and bidder independence depart from what the bid sheet implies, and where an investigator ought to look.

**Keywords:** public procurement; favoritism; bid rigging; record linkage; Ukraine; Prozorro

# 1. Introduction

December 2023 found the education department of Marhanets city council, in Ukraine's Dnipropetrovsk region, awarding a single contract of 233.2 million hryvnia to repair the town's Lyceum No. 11. There was no tender. Instead, the contract went directly to BK Profizhytlobud, a construction firm that, in the same year, collected another 190.1 million hryvnia in emergency direct contracts from the town's water utility. Large though it was, the lyceum contract was hardly out of character for the department: from 2018 to 2025, direct and negotiated awards made up 84.7 percent of its 419.6 million hryvnia in contract spending, and the one repair job alone accounted for 55.6 percent of everything it spent. When the State Audit Service (DASU) examined the contract, it found—and had corrected—a pricing violation; it found no violation, however, in the decision to buy without competition. Wartime rules allowed emergency works to be bought directly, and the contract, in other words, may well have been lawful.

Impartial governing and institutions enable growth through trust, cohesion, and functionality, while partiality leads to corrupt practice and public distrust of governing agencies. The latter has the power to undermine the foundation of a nation and to leave the people it is built to serve vulnerable. Lawful or not, then, the Marhanets contract illuminates the problem at the heart of this paper. Every hryvnia of it sits in the public record, for when a Ukrainian hospital, school, or military unit buys something through Prozorro, every bid is published, and anyone can see who bid, at what price, and which bid won. That transparency is the reason the system exists; it is also its limit. A bid sheet records prices and outcomes; it does not record that the winner has supplied this buyer for six years, that the cheaper loser had never sold to it, that the buyer sends most of its money to one firm while its neighbors spread theirs, or that two "competing" bidders have the same owner and gave the same phone number in their bids. Each of those facts sits in a different public record, and none appears on the sheet itself.

This paper asks one question: is Ukraine's public procurement as competitive as it looks once the bid sheet is linked to the records that show who stands behind it? Competition can fail in two places, and we study both. On the buyer's side, a buyer can treat bids differently depending on who submitted them, or channel its money to a favored supplier, so that price decides less than the rules say it should. On the bidders' side, bidders can be connected, so that a lot that appears to draw three competitors in fact has one interest behind several bids. By linking Prozorro's bids to each buyer's full award history, to the company register, to the contact details bidders give, and to the findings of the Antimonopoly Committee of Ukraine (AMCU) and DASU, we aim to show where award decisions and bidder independence depart from what the bid sheet implies and, in so doing, to point those charged with guarding the public purse toward the decisions, buyers, and firms most worth a second look.

We first establish that price usually decides. Most awards go to the cheapest bid (Section 5), so Prozorro works mostly like an auction, and it is the departures from price that need explaining. We then show, in two ways, that buyers favor firms they know. In close wartime contests between a buyer's incumbent and an outsider, the narrowly cheapest outsider was disqualified 35.1 percent of the time, against 14.6 percent for an incumbent, or 2.4 times as often (Section 6). We estimated this comparison twice, the second time from independently built data and code, which gives 36.4 against 14.8 percent, and we report both. Across the whole buyer, local buyers concentrate their spending on one supplier far beyond their regional peers, and favored suppliers draw more direct awards (Section 7); where the state auditor examined tenders won by a favored supplier, it more often found that the winner should not have won.

We then show that some competition is staged. When two firms that keep bidding against each other share a registered owner, the AMCU later named both firms in bid-rigging decisions 8.4 times as often as other recurring rivals (10.1 against 1.2 percent). When owners, signatories, and bid contacts are separated, rivals linked by an owner or a contact are named together in the same decision at about 27 times the rate of other recurring rivals (Section 8). The remainder of the paper covers the models we built to run these checks at scale and how each performed on data it never saw (Section 9), who would use each check (Section 10), and what we would recommend to the regulators (Section 11).

These results carry different evidentiary weight, and we would be remiss not to say so at the outset. The outsider gap is a measured difference in how an award decision treats two kinds of firm. It is not a measure of bribery, and some of it may reflect a buyer's legitimate caution about a supplier it does not know. The concentration results describe where money goes, not why. And if the linked-rival result ties rivals to the regulator's own findings of collusion, it also inherits whatever the regulator chose to investigate. Section 14 sets out what the records let us say about corruption and where that inference ends. Not every result, moreover, was checked twice. Where a result comes from a single analysis that we did not re-run or recheck, the text says so, and Appendix C gives the status of each result.

# 2. How a Prozorro Tender Works

Prozorro is Ukraine's electronic procurement system. Public buyers—ministries, municipalities, hospitals, schools, state companies, and military units—publish their tenders on it, and bidders submit through commercial marketplaces connected to the central database. Everything we use comes from the public record of that database (Prozorro, 2026).

A tender is one purchase a buyer announces on Prozorro, with an expected value (the budget) and a deadline for bids. A tender can be split into lots, each awarded separately with its own bids and its own winner; the lot, then, is the unit of competition and the unit we use for who bid against whom. Small purchases use simplified procurement and larger ones open tenders. Since 19 October 2022 most open tenders have run under the "peculiarities" approved by Cabinet of Ministers Resolution No. 1178 for the period of martial law (Cabinet of Ministers of Ukraine, 2022). Buyers can also contract directly, without competition, within the limits the law sets, as the Marhanets education department did.

Bids are sealed until the deadline, after which, in open procedures, an electronic reverse auction runs: bidders see the current best price, though not the bidders' names, and may lower their own (Law No. 922-VIII, art. 29). The system ranks the final prices; it does not award the contract. After the ranking, the buyer examines the best-ranked bid for compliance with the tender documentation, normally within five working days, extendable to twenty (art. 29(9) and 29(10)). That examination falls to the buyer's authorized person, an employee designated as responsible for the buyer's procurement (art. 1). If the buyer rejects the bid, it moves to the next bid in the ranking (art. 29(11)); the rejection is published as an "unsuccessful" award on that bid, and a rejected bidder can complain to the AMCU, which also serves as the procurement review body. In a price-only lot, then, the buyer cannot choose a more expensive bid over a cheaper one by preference; it can do so only by finding the cheaper bid non-compliant. More than a formality, that compliance check is the one moment in a price-only tender where the law leaves the buyer real discretion—and, as we shall see, the moment where familiarity matters most.

The AMCU and its regional offices investigate anticompetitive concerted actions that distort the results of tenders, an offense under articles 6(2)(4) and 50(1) of the Law on Protection of Economic Competition (Law No. 2210-III). In the 2025 peer review of Ukrainian competition policy by the Organisation for Economic Co-operation and Development, the AMCU reported that 99 percent of its cartel investigations are bid-rigging cases, investigated by its regional offices (OECD, 2025). A buyer must reject a bidder held liable for such an offense within the previous three years (Law No. 922-VIII, art. 17(1)(4)), and the same ground appears in Resolution No. 1178. The AMCU publishes the firms it has found liable as an open register (Antimonopoly Committee of Ukraine, 2026).

The State Audit Service, for its part, monitors individual procurements and publishes a written conclusion for each monitoring. Until October 2024 each conclusion carried codes for the violations found, including whether the winning bid should have been rejected. We use those codes as a second outside record of what went wrong.

What a bid sheet shows, then, is as important as what it leaves out. For each lot it lists the bidders' identification codes, their prices, the status of each bid, and the award decisions. It does not show whether a bidder has sold to this buyer before, which requires the buyer's full award history across every procedure, including direct contracts that never appear on a competitive bid sheet. Nor does it show how the buyer's spending compares with that of similar buyers nearby, who owns or signs for each bidder (recorded in the state company register, the EDR), whether two bidders gave the same contact details in their bid documents, or whether the regulator or the auditor later found something. Table 1 lists the records we link.

Table 1. The records linked in this report

| Record | What it adds to the bid sheet | Coverage used | Link key |
|---|---|---|---|
| Prozorro bids and award decisions | Prices, bid status, which bid was rejected or awarded, and when | 6,154,661 bids in 2,744,877 tenders published 1 Jan 2020 to 26 Nov 2026 | Tender, lot and bid identifiers |
| Prozorro tender table, every procedure | Each buyer's award history, including direct contracts | 28,753,062 tenders, 27,028,363 with a recorded winner and award date (Feb 2015 to 17 Apr 2026) | Buyer and supplier codes |
| Company register (EDR) | Founders, beneficial owners and registered signatories of each company | 6,262,548 rows on 1,831,389 companies, snapshot of 29 Sep 2026 | Company code, then person name |
| Bid contact details | The phone number and e-mail address given in each bid | 2,386,909 tenders, Dec 2019 to Apr 2026 | Tender and bidder code |
| AMCU register of bid-rigging findings | Which firms were held liable, in which decision, on what date | 6,989 firm-decision rows in 2,957 decisions, 24 Apr 2018 to 29 Oct 2026 | Company or sole-trader code |
| DASU monitoring conclusions | What the state auditor found wrong in a procurement | 22,038 written conclusions | Tender identifier |
| Court verdicts and the anti-corruption register | Criminal convictions for corruption-related offenses | 43,477 criminal verdicts, 1,765 concerning procurement | Company code and case number |

Notes: Counts are from the tables used in the analysis (Appendix A). The company register identifies people by name only, so person links are matched on names that appear on at most ten companies nationally (Section 4). The AMCU register lists firms and decisions but not the tenders a decision concerns. A decision is counted by its number and date, because the register spells the issuing body several ways.

# 3. Discretion, Collusion, and the Literature

A large literature asks whether giving buyers discretion helps them use what they know about suppliers or helps them favor the suppliers they like. The answers point both ways. If Coviello et al. (2018) find, for Italian public works, that more discretion raises the probability that the same firm wins repeatedly without worsening observed outcomes, Szucs (2024) finds for Hungary that discretion raises prices and selects less productive contractors, and Baránek and Titl (2024) find that favoritism toward politically connected firms in the Czech Republic raises prices by about 6 percent of estimated costs with no gain in quality. Fazekas and Kocsis (2020), meanwhile, build cross-national corruption-risk indicators from procurement records, with single bidding chief among them.

Our buyer-side work looks in two places. Inside the one step where Ukrainian law leaves the buyer discretion even in a price-only tender—the compliance check of the cheapest bid—we compare how that check treats incumbents and outsiders whose prices are almost the same. Across the whole buyer, we measure how far its spending concentrates beyond what similar buyers nearby do, using the Herfindahl-Hirschman Index (HHI) that competition authorities use for market concentration (U.S. Department of Justice & Federal Trade Commission, 2010, 2023).

The empirical literature on collusion, by contrast, tests bidding patterns against what competition would produce. Porter and Zona (1993) show that cartel members' losing bids in Long Island highway auctions were unrelated to cost in a way the low cartel bid was not. Conley and Decarolis (2016) detect coordinated entry and bidding in Italian average-bid auctions and validate the method against a court case. Kawai and Nakabayashi (2022) detect collusion in Japanese procurement from the pattern of rebids after a failed first round, and Chassang et al. (2022) show that a missing mass of close losing bids is inconsistent with competition under weak assumptions. A second strand builds statistical screens from the distribution of bids: Imhof et al. (2018) use dispersion screens that led the Swiss competition authority to open an investigation, Huber and Imhof (2019) combine such screens with machine learning, and Wachs and Kertész (2019) detect candidate cartels from the network of co-bidding firms. Clark et al. (2018), for their part, estimate how prices and entry changed in Montreal after an investigation broke up collusion and corruption. Most of these methods use the bids themselves. Ours uses who the bidders are, and in the pair analysis the regulator's decisions serve as an external test rather than as a training label.

On Ukraine, Kovalchuk et al. (2019) evaluate the move to Prozorro and find some evidence of more bidders, savings, and shorter contracting times, and the OECD's peer review describes the AMCU's enforcement and its concentration on bid rigging (OECD, 2025). We are not aware of published work that links Prozorro award decisions to buyers' full award histories, or Prozorro bidders to the company register and the AMCU register, at the scale we attempt here.

# 4. Linking the Records

## 4.1 Sources

All of our data are public. We read Prozorro's records through a Snowflake warehouse built from Prozorro's public interface (Prozorro, 2026) and refreshed nightly from its modification feed since November 2026. The company register (Ministry of Justice of Ukraine, 2026) and the AMCU register (Antimonopoly Committee of Ukraine, 2026) come from the Ukrainian open-data portal, and the DASU conclusions and court verdicts from their public registers (State Audit Service of Ukraine, 2026; State Judicial Administration of Ukraine, 2026). The tender table holds 28,753,062 Prozorro tender records, about 28.7 million, from 2015 to 2026. Linking these records by company code is what lets us test whether the competition is real.

## 4.2 Bids and Award Histories

We built the bid table from the raw tender documents rather than from a derived lot table, because we need each bid's own award decisions. It holds every bid in the competitive procedures in tenders created from 1 January 2020, which comes to 6,154,661 bids in 2,744,877 tenders published up to 26 November 2026. For each bid it records the final price after any auction, the sealed price before the auction where the platform publishes it (from 2025), the bid's status, and whether the buyer issued it an active (winning) or unsuccessful (rejected) award decision, with dates.

Whether a firm counts as a buyer's incumbent depends on every earlier award, including direct contracts that have no bids. We therefore take award histories from the tender table, which covers every procedure: 28,753,062 tenders, 27,028,363 of them with a winner and an award date, from February 2015 to 17 April 2026. For tenders after April 2026 we add the competitive awards recorded in the bid table. The buyer-side concentration analysis in Section 7 works from the same award records, which it counts as 27.75 million awards and 208,287 buyer-years.

## 4.3 The Company Register and Bid Contacts

The EDR snapshot of 29 September 2026 lists 6,262,548 founders, beneficial owners, and registered signatories of 1,831,389 companies. The register names people but gives them no identifiers, so two different people with the same name look identical. We strip role words from names and keep a name only if it appears on at most ten companies nationally. Corporate founders—companies that found another company—form a separate link type, while sole traders, who bid under a personal tax code, cannot be joined to the company register at all.

Each bid also carries the bidder's contact phone number and e-mail address. We normalize them, and we treat any phone number or address that appears on the bids of more than five different firms as belonging to an agent or an accountant rather than to a firm, and drop it. Each of these choices trades missed links for fewer false ones; each, therefore, makes our link counts a lower bound.

## 4.4 Enforcement, Audit, and Court Records

The AMCU publishes its register of firms held liable for anticompetitive concerted actions in tenders as weekly spreadsheet snapshots. We merged every snapshot into one table and froze the load of 9 November 2026: 6,989 firm-decision rows naming 4,944 firms (2,037 of the rows are sole traders), dated 24 April 2018 to 29 October 2026. The register spells the issuing body several ways and sometimes writes the decision number with "№," so we identify a decision by its number, stripped of "№" and spaces, and its date; that gives 2,957 decisions. An earlier version of this analysis also keyed on the issuing body and counted 3,499; Appendix A explains the correction and what it changed. The register does not, however, record which tender a decision concerns.

We use 22,038 written DASU monitoring conclusions, though in October 2024 DASU stopped attaching violation codes to them (Section 9). From the court register we downloaded 43,477 criminal verdicts for fraud, embezzlement, abuse of office, and bribery. Of these, 1,765 concern procurement, and 1,157 of those are convictions.

## 4.5 What the Data Leave Out

One gap matters above the rest. Under martial law some procurement goes unpublished, and some previously published tenders have since been hidden. Our results describe published procurement only, and secret wartime defense purchases are not in these records at all. What our data contain on defense purchasing is therefore a selected sample of what the state buys—and, quite possibly, not the part where the largest risks sit.

# 5. Price and Its Exceptions

Before looking for departures from price, we asked how far price explains who wins. We fit a logistic regression on bids from lots where every bidder had a price, trained on bids placed before the full-scale invasion and tested on 817,284 wartime bids. Whether a bid was the lowest predicts whether it won with a ROC AUC of 0.795; how often the bidder had already won from this buyer gives 0.565 on its own. Price, track record, firm size, and the number of bidders together give 0.841, and at a 0.5 threshold that model is right about 81 percent of the time (precision 73.0 percent, recall 73.2 percent). These are explanatory models: whether a bid ended up lowest, and how many firms bid, are known only after bidding, so the models describe how awards were decided, not what a bidder could know in advance.

For the most part, then, Prozorro works like an auction; yet Table 2 shows where it does not. A lowest-priced bid from a firm that had never won from this buyer won 68.6 percent of the time before the invasion and 66.8 percent in wartime, so it lost about one time in three (31 and 33 percent). A lowest-priced bid from a firm with earlier wins from the buyer won 92.7 to 95.5 percent of the time before the invasion, losing only 5 to 7 percent, and somewhat less often in wartime (84.5 to 89.9 percent).

Table 2. Win rates by price position and track record with the buyer

| Bid | No earlier win at this buyer | 1 to 2 earlier wins | 3 to 9 | 10 or more |
|---|---|---|---|---|
| Lowest price, before the invasion | 68.6% | 92.7% | 95.5% | 94.8% |
| Lowest price, wartime | 66.8% | 84.5% | 86.5% | 89.9% |
| Not lowest, before the invasion | 7.7% | 20.8% | 20.2% | 14.3% |
| Not lowest, wartime | 12.2% | 19.2% | 19.5% | 16.4% |

Notes: Every competitive bid on a lot where all bidders had a price, in the lot-bid table built on 5 November 2026 (tenders ending 31 December 2019 to 17 April 2026). "Earlier wins" uses tender dates. Source: authors' calculations from Prozorro records.

The gap between newcomers and familiar firms in Table 2 is descriptive; it mixes the buyer's treatment of the bid with differences between the firms and the lots. Section 6 isolates the treatment.

# 6. Strangers to the Buyer: Outsiders in Close Contests

## 6.1 Design

We study lots of open tenders and simplified procurements that award on price alone, in hryvnia, with a positive budget, that have at least two bids that reached evaluation and at least one award decision by the buyer, and that have one bid per firm. A contest is the two lowest final bids in such a lot, from two different firms, with no tie at first or second place and a gap of at most 0.5 log points (about 65 percent). A firm is the buyer's incumbent if it received at least one award from this buyer, by any procedure, before the tender was published, and an outsider otherwise; we keep the mixed contests, in which exactly one of the two lowest bidders is an incumbent.

The running variable is x = log(incumbent's price / outsider's price), so the outsider's bid is the cheaper of the two when x is positive and the incumbent's when x is negative. The outcome is whether the buyer disqualified the cheapest bid, that is, gave it an unsuccessful award decision. We fit local linear regressions on each side of x = 0 with a triangular kernel and a bandwidth of 0.031 log points (about 3.1 percent), the bandwidth our first estimate chose by a mean-squared-error criterion; we keep it so that the two estimates are comparable, and we also report bandwidths from 1 to 10 percent. The reported rates are the two fitted intercepts at x = 0, and the gap is their difference, computed before rounding. Standard errors are clustered by buyer, and a buyer that appears on both sides contributes to the covariance of the two intercepts. Our intervals are conventional: we do not apply the bias correction of Calonico et al. (2014), and the stability of the estimate across bandwidths is our check on smoothing bias.

The logic of the design is simple: every lot in the sample has one incumbent and one outsider among its two cheapest bids. Near x = 0 their prices are almost identical, and which of the two ends up cheaper by a fraction of a percent says little about either firm or the lot. Comparing the fitted disqualification rate just right of zero with the rate just left of it, then, compares the buyer's treatment of an outsider's cheapest bid with its treatment of an incumbent's in otherwise similar contests. The comparison does not tell us whether a disqualified bid deserved it, and it is not a randomized experiment in who is an outsider; Section 6.4 takes up what the gap can and cannot be attributed to.

The main sample is the period of Resolution No. 1178, tenders published from 19 October 2022 to 31 December 2025, which is also the main sample of our first estimate. We also report tenders published before the full-scale invasion (from 19 April 2020, the start of the amended procedures in the first estimate's period definitions, to 23 February 2022), the months between the invasion and the resolution, and tenders published from 1 January to 30 September 2026, which the first estimate held out. Table 3 shows how the sample is built.

Table 3. Sample construction, lots by period

| Step | Before invasion, Apr 2020 to Feb 2022 | Invasion to Res. 1178, Feb to Oct 2022 | Res. 1178, Oct 2022 to Dec 2025 | 2026, Jan to Sep |
|---|---|---|---|---|
| Price-only lots with 2+ evaluated bids | 177,621 | 32,980 | 297,093 | 62,388 |
| One bid per firm | 177,533 | 32,967 | 297,034 | 62,378 |
| Two different firms, no tie at ranks 1 and 2 | 175,929 | 32,695 | 294,305 | 62,105 |
| Gap between the two lowest bids at most 0.5 log points | 172,545 | 32,115 | 287,145 | 60,589 |
| Buyer made an award decision | 166,629 | 31,204 | 277,444 | 58,988 |
| Mixed: exactly one incumbent | 75,413 | 14,901 | 122,321 | 24,385 |
| Both incumbents (excluded) | 31,602 | 7,060 | 63,076 | 15,850 |
| Both outsiders (excluded) | 59,614 | 9,243 | 92,047 | 18,753 |
| Buyers with a mixed contest | 12,406 | 4,114 | 12,862 | 4,785 |

Notes: Lots of open tenders (aboveThreshold, aboveThresholdUA, aboveThresholdEU) and simplified procurements (belowThreshold) that award on price alone, in hryvnia, with a positive budget, by tender publication date. Evaluated bids have status active or unsuccessful. Source: authors' calculations from Prozorro records.

The rebuild's main sample of 122,321 contests is smaller than the first estimate's 125,817, and the reason is instructive. The first sample included lots in which the buyer had not yet made any award decision, counting the cheapest bid in them as not disqualified. Without our award-decision filter, the rebuild finds 126,418 mixed contests in the same period, 601 (0.5 percent) more than the first estimate. The filter removes 4,081 contests and the one-bid-per-firm rule removes 16. The remaining difference comes from how the two builds date the period, the first build's exclusion flags, the source of award histories, and the extract date.

## 6.2 Results

The difference is stark. Our first estimate found that a narrowly cheapest incumbent is disqualified 14.6 percent of the time and a narrowly cheapest outsider 35.1 percent, 2.4 times the incumbent rate: a gap of 20.4 percentage points (95% CI 18.9 to 21.6) across 125,817 contests under the wartime rules. That interval is robust bias-corrected (Calonico et al., 2014); the conventional interval around 20.4 is 19.1 to 21.8. Before parsing any 2026 tender we wrote down a prediction for 2026, and the first estimate then gave 18.7 points (16.1 to 20.7) for January to September 2026.

Figure 1 shows our independent rebuild on 122,321 contests in the same period. When the incumbent's bid is narrowly cheaper, just left of zero, the fitted rate at which buyers disqualify the cheapest bid is 14.8 percent; when the outsider's bid is narrowly cheaper, it is 36.4 percent. The gap is 21.5 percentage points (95% CI 20.5 to 22.6), estimated from 66,494 contests at 10,527 buyers within the bandwidth (Table 4), and the two estimates agree within their intervals. The raw shares within the bandwidth are 15.2 percent (5,097 of 33,572) and 39.1 percent (12,871 of 32,922). If the fitted outsider rate is lower than the raw share, it is because disqualification rises with the size of the outsider's price advantage, and the fitted rate is the rate at a tie.

The rate on the left matters, too: an incumbent's narrowly cheapest bid is rejected about one time in seven, so rejection is common even for familiar suppliers. What changes at zero is that the same narrow price advantage is about two and a half times as likely to be overturned when an outsider holds it. And when the outsider's cheapest bid is disqualified, the contract usually goes to the runner-up, which here is the incumbent: the fitted rate at which the runner-up is awarded the lot is 25.2 percent when the outsider was cheapest and 6.5 percent when the incumbent was, a jump of 18.7 points. Because the cheapest bid in a price-only lot can lose only by being found non-compliant, "the cheapest bid lost" and "the cheapest bid was disqualified" are, in this sample, nearly the same event.

![Figure 1. The cheapest bid is disqualified far more often when it comes from the buyer's outsider. Close contests between a buyer's incumbent and an outsider, tenders published 19 October 2022 to 31 December 2025. Each point is the share of contests in a 0.5-point bin of the price gap in which the buyer disqualified the cheapest bid; point area is proportional to the number of contests. Left of zero the incumbent's bid is the cheaper; right of zero the outsider's is. Lines are weighted linear fits to the bins within 5 points of zero, for display; the estimate in the text and in Table 4 is a local linear regression with a triangular kernel and a 3.1-point bandwidth, with standard errors clustered by buyer.](figures/figure1_close_contests.png)

Table 4. Disqualification of the cheapest bid in close contests, Resolution 1178 period

| Outcome and specification | Fitted rate at the tie, incumbent cheapest (%) | Fitted rate at the tie, outsider cheapest (%) | Difference (points) | 95% CI | Contests (left / right) |
|---|---|---|---|---|---|
| Cheapest bid disqualified, bandwidth 3.1% (main) | 14.8 | 36.4 | 21.5 | 20.5 to 22.6 | 33,572 / 32,922 |
| Bandwidth 1% | 15.4 | 36.5 | 21.1 | 20.0 to 22.3 | 25,804 / 25,295 |
| Bandwidth 2% | 15.1 | 36.3 | 21.3 | 20.2 to 22.4 | 30,630 / 30,084 |
| Bandwidth 5% | 14.7 | 36.7 | 22.0 | 21.0 to 23.0 | 37,582 / 37,335 |
| Bandwidth 10% | 14.7 | 37.6 | 22.8 | 21.9 to 23.7 | 44,766 / 46,158 |
| Difference in raw means within 1% | 14.8 | 37.5 | 22.7 | 21.7 to 23.6 | 25,804 / 25,295 |
| Cheapest bid lost the lot, bandwidth 3.1% | 14.9 | 36.4 | 21.6 | 20.5 to 22.6 | 33,572 / 32,922 |
| Runner-up awarded the lot, bandwidth 3.1% | 6.5 | 25.2 | 18.7 | 17.8 to 19.6 | 33,572 / 32,922 |
| First estimate, bandwidth 3.1% | 14.6 | 35.1 | 20.4 | 18.9 to 21.6 | 34,020 / 34,150 |

Notes: Mixed contests in tenders published 19 October 2022 to 31 December 2025 (Table 3). Local linear regression on each side of a zero price gap, triangular kernel; the rates are the two fitted intercepts and the difference is computed before rounding. Standard errors clustered by buyer (10,527 buyers at the main bandwidth). The last row is our first estimate, made with different code from a separately built copy of the same public records, on 125,817 contests. Its outsider rate is the incumbent rate plus the estimated jump, and its interval is the robust bias-corrected one, centered on 20.2 (conventional interval 19.1 to 21.8). It was not re-run from its own inputs for this report.

Source: authors' calculations from Prozorro records.

## 6.3 How the Gap Varies

Nor does the gap fade with time. It stood at 23.7 points in the last months of 2022, 21.7 in 2023, 20.6 in 2024, and 21.7 in 2025 (Appendix Table B1). It is 22.5 points in open tenders and 15.7 points (12.7 to 18.6) in simplified procurements; it is largest when the two firms were the only bidders (26.7 points), and smaller with three or four bids (16.8) and five or more (13.6). With more bidders, the buyer has more people watching its decision, more of whom can complain, and a rejection passes the lot to someone other than the incumbent more often. We cannot tell these explanations apart.

In 2026 tenders, which the first estimate held out, it gives 18.7 points (16.1 to 20.7) for January to September 2026, and the rebuild gives 19.2 points (17.1 to 21.2). Before the full-scale invasion the gap is larger, 27.3 points, but in those years firms sorted around the price tie in a way that undermines the design: in the first analysis, incumbents won 72 percent of these near-ties in open tenders before Resolution 1178, which is itself a warning sign. We treat the pre-invasion number as descriptive only.

## 6.4 What Could Explain the Gap

The obvious explanation is that firms new to a buyer submit worse bids, whether because they are more likely to get the paperwork wrong or because they are weaker firms. Though this is not entirely false, when examined closer it accounts for only part of the gap, and we test it three ways. First, we compare the same firm with itself. Within 1 percent of the tie the simple gap is 22.7 points; with fixed effects for the firm that holds the cheapest bid it is 16.0 points (15.0 to 17.0), estimated from 34,290 contests involving 3,698 firms seen both as an incumbent and as an outsider. Fixed differences between firms, in other words, account for about 30 percent of the gap, while the remaining 16 points arise within firms, from the firm's relationship with the buyer; the first analysis put the within-firm gap at 14.4 points. Second, if inexperience were the cause, experienced outsiders should be spared. They are not. Outsiders with no earlier award anywhere face a gap of 23.0 points (18.0 to 28.1), and outsiders with a hundred or more earlier awards from other buyers face 21.3 points (20.1 to 22.6). Third, in contests between two outsiders, one experienced (ten or more earlier awards) and one not (at most two), the inexperienced firm's cheapest bid is disqualified only 2.4 points more often (−0.9 to 5.7). General inexperience produces a small gap at most. Being unknown to this buyer produces a large one.

A second concern is that firms manipulate which side of the tie they land on. Final prices come out of a live auction, and a firm that expects to be rejected might bid differently from one that expects to win; if firms sorted around the tie, the comparison would be contaminated. We have not run the formal density test of McCrary (2008), but a simple count shows no bunching: there are 20,229 contests within half a percent on the incumbent's side and 20,152 on the outsider's. False cutoffs at ±4 and ±6 percent of the price gap show no jumps, with estimates between −1.9 and +0.4 points and all intervals covering zero. When the running variable is the sealed bids submitted before the auction, which firms set without seeing their rivals, the gap is 14.8 points (10.9 to 18.7) for 2025 tenders, where sealed prices are published, and 10.3 points (6.5 to 14.1) in 2026. The sealed-bid gaps are smaller, in part because the sealed ranking does not always survive the auction, which dilutes the comparison; we do not separate that from any sorting in final prices.

A third concern is that some buyers reject more bids of every kind, so that the gap merely reflects where outsiders bid. Yet with buyer fixed effects within 1 percent of the tie the gap is 21.8 points (20.8 to 22.8); it arises within buyers.

Finally, the rejections might have been justified, and nothing in our data says whether any single disqualification was legally right. Our first analysis looked at the complaints that rejected bidders file with the AMCU. Narrowly cheapest outsiders complained more often—the complaint rate jumps from 1.7 to 5.7 percent—but the AMCU upheld complaints from outsiders and incumbents at similar rates: 42.8 percent for incumbents, with a difference of +3.3 points (standard error 3.3) for outsiders. A high upheld rate for both groups says that many contested disqualifications were wrong; a similar rate means the complaint record does not show outsiders' rejections to be more often wrong than incumbents'.

## 6.5 Where the Gap Arises and What It Costs

Our first analysis also traced where and how the gap arises and what it costs (Table 5). These results come from that analysis alone; the rebuild did not re-estimate them.

Table 5. Where the outsider gap arises and what it costs (first analysis)

| Question | Result |
|---|---|
| Where | 17.0 of the 20.4 points come from the buyer rejecting the bid at qualification, before any contract is drafted. Counting every missed 24-hour correction as the outsider's own fault, 11.5 points remain. Outsiders asked to correct a document are rejected afterward about twice as often as incumbents (36.6% against 16.2%) |
| Who | With firm fixed effects the same company is penalized 14.4 points at buyers where it is new. Outsiders with more than a hundred prior contracts elsewhere face the same gap (20.9 points) |
| When | The gap grows with the incumbent's history at the buyer (14.3, 18.6 and 26.2 points for one, a few and many prior awards). It fades when the incumbent's last contract is more than three years old, and drops by 16.4 points once the outsider has its first contract there |
| Steering to a favorite | Not supported. An incumbent third in line raises the outsider's rejection as much as one second in line (+0.7 points, not significant) |
| Grounds | Rejections cite written, objective grounds. Neither DASU nor the AMCU treats outsiders' rejections as unlawful more often than incumbents' (the AMCU upholds complaints at similar rates for both) |
| Lots that fail | Lots fail 4.1 points more often |
| Price paid | Where the cheaper outsider is overturned, the buyer pays a median 6.1% more |
| Total cost | About UAH 3.3 billion across reversed lots, a rough extrapolation |
| Runner-up awarded | 6.4% → 24.1% (+17.6 points) |
| Allowing for sorting | In the cleanest period, allowing for bidders sorting around the cutoff, the estimate stays between 16.9 and 21.8 points |

Notes: From the first analysis, not re-estimated in the rebuild. The rebuild reproduces the within-firm direction (16.0 points) and the experience result (Section 6.4).

Read together, these results describe an outsider penalty: formal requirements enforced more strictly against firms the buyer does not know, rather than contracts steered to one favorite.

## 6.6 What the Gap Shows

The gap shows that in Ukraine's price-only tenders, the buyer's compliance check treats a narrowly cheapest bid differently depending on whether the buyer has paid the bidder before, and that most of the difference survives comparing the same firm with itself.

To be sure, it does not show that the buyer was paid to reject the outsider. A buyer that has had a good experience with one supplier and none with a newcomer may read the newcomer's documents more strictly with no improper motive at all. The design rules out several mechanical explanations, but it cannot separate honest caution from favoritism. Caution or favor, however, the result is the same: both defeat the purpose of a price-only rule, and both cost the buyer the price difference whenever a compliant outsider is rejected.

# 7. Favored Suppliers: Concentration and Its Channels

If Section 6 looked at one decision, this section looks at where each buyer's money goes over years, and asks which buyers steer it and through which channels. The concentration figures come from our buyer-side analysis and were not rechecked; for the three channels and the two example buyers, a recheck against the same award records on 17 November 2026 is reported beside each first result.

## 7.1 Measuring Concentration

The Herfindahl-Hirschman Index measures how concentrated a buyer's spending is among its suppliers: it takes each supplier's share of the buyer's money, squares it, and adds the squares, so a buyer that gives 50 percent to one firm, 30 percent to another, and 20 percent to a third has an HHI of 2,500 + 900 + 400 = 3,800. A hundred equal suppliers give 100; a single supplier gives 10,000. US merger guidance treated markets above 2,500 as highly concentrated (U.S. Department of Justice & Federal Trade Commission, 2010), and the 2023 guidelines lowered that line to 1,800 (U.S. Department of Justice & Federal Trade Commission, 2023).

In the buyer-side analysis the median buyer has an HHI of 2,067, and 39.5 percent of buyer-years exceed 2,500. The median top supplier takes 35.0 percent of a buyer's spending, and more than a quarter of buyers give more than half to one firm. The analysis covers 208,287 buyer-years with at least five awards from 2018 to 2025, measures spending in December 2021 hryvnia, and excludes defense buyers, a masked supplier code, and implausible amounts. Two points of definition matter. One of its charts gives 211,129 buyer-years and starts in 2017, a discrepancy we have not yet reconciled; and a second measure, over contested lots only, is much lower: the median buyer's top supplier wins 11.5 percent of its contested lots (10,096 buyers with at least 20). Concentration over all spending, including direct awards, is a different quantity from concentration among competitive lots.

Concentration alone, of course, is no red flag. A hospital buys gas from the only pipeline, and a buyer that purchases a few times a year looks concentrated by chance.

## 7.2 Separating Favoritism from Natural Concentration

We therefore compare each buyer with its peers. The null hypothesis is that a buyer spreads its money like the average of its regional peers in the same sector; the alternative is that it channels money to one vendor far beyond normal peer supply. We first set a peer baseline from neighboring buyers in the same sector, then adjust for volume to remove the distortion from buyers that purchase only a few times a year. The concentration left over is the excess favoritism gap, and it persists over time: odd and even months give a split-half correlation of 0.48. A vendor counts as favored when it captures at least five times its peer market share, with false-discovery control.

Local buyers steer more money to one supplier (Figure 4). City councils and municipal departments (local authorities), the Marhanets education department among them, show an excess HHI of 1,228 points above their peers, 3.4 times the excess of central ministries (365). Municipal enterprises and hospitals (general public bodies) are close behind at 1,181, or 3.2 times. Perhaps central ministries face more media scrutiny; we have not tested it.

![Figure 4. Local buyers steer more money to one supplier than their regional peers do. Excess HHI above regional peers in the same sector, by buyer group. Values from the buyer-side analysis; not rechecked.](figures/figure4_buyer_concentration.png)

## 7.3 How Buyers Steer Money to a Favorite

Through which channels, then, does money reach a favorite? We compared favored vendors with ordinary winners on three possible channels, and Table 6 shows the first result for each and what the recheck found.

Table 6. Three channels of favoritism: first results and rechecks

| Channel | First result | First verdict | Recheck (17 Nov 2026) |
|---|---|---|---|
| Disqualifying a cheaper rival in an open auction | Favored 10.35% vs ordinary 12.24% (0.85x) | Rejected | Not detected on the second favored set (Section 7.4) either: the cheapest bid lost on 25.8% of favored wins against 24.5% (observed over expected 1.24, CI 0.98 to 1.49). On a first-pass rebuild of the first favored list, favored winners won 24.17% vs 11.87% when a cheaper rival bid (1.70x within bidder count and period), which a per-win rate can hide |
| Direct award above 200,000 UAH, no tender | Favored 38.73% vs ordinary 26.16% (1.48x) | Confirmed | Gap reproduced at 1.49x on a rebuilt list. It shrinks to 1.22x within the same buyer and 1.08x within buyer, product division and period, and reverses to 0.86x when utilities are included (first pass). Most of the gap is between buyers |
| A losing rival that shares an owner with the winner | 0.1099% vs 0.0635%, about 0.110% vs 0.064% (1.73x, CI 1.03 to 2.91) | Confirmed | Holds in direction: 1.55x (1.41 to 1.72) within period on a rebuilt list. Rare (0.2% to 0.4% of favored lots) and mostly before the invasion; 0 of 3,032 wartime lots on our list. The interval treats lots as independent, but most linked lots sit in two tenders |

Notes: First results are from the buyer-side analysis. The rechecks were run on 17 November 2026 against the same award records; "first pass" marks rechecks whose verifying pass did not run.

Taken together, the three channels tell us three things. Favored vendors do not gain by having their cheaper rivals disqualified, which fits the outsider result in Section 6: disqualification hits unknown firms in general, not the rivals of one favorite. Favored vendors do get more large contracts without a tender, but mostly at buyers that use direct awards a lot, not within buyers. And staged rivals exist, though they are rare in this setting; Section 8 measures staged competition directly.

## 7.4 What the State Auditor Found Where Suppliers Are Favored

We built a second, simpler measure of favoritism and tested it against an outside record. A supplier is favored at a buyer when it wins there at least twice as often as its record elsewhere predicts, using a Poisson test with Benjamini-Hochberg false-discovery control. That gives 371 favored buyer-supplier relationships at 291 buyers, or 0.9 percent of relationships.

DASU's findings line up with this measure: at the same buyers, tenders won by the favored supplier were audited more often (6.31 against 4.14 percent). When an audit carried violation codes, DASU recorded a violation in choosing the winner—"the winning bid should have been rejected"—in 54.6 percent of them (137 of 251), against 37.7 percent (1,005 of 2,668) for other tenders at those buyers. That is 1.45 times as often (p = 2.3e-7; Mantel-Haenszel odds ratio 1.84; buyer-clustered z = 3.38), and the rate is still 50.2 percent with the three largest buyers removed. The AMCU record, by contrast, does not line up: firms the AMCU found guilty of bid rigging are favored no more often than other firms (0.9 against 0.9 percent, p = 0.71). Far from a contradiction, the split makes sense: favoritism is the buyer's behavior, and DASU audits buyers; bid rigging is the bidders' behavior, and the AMCU judges bidders. The two records divide just as the two halves of this paper do.

Indeed, the pattern holds even for individual procurement officers. For 161 officer-supplier pairs (137 officers), DASU found a violation in choosing the winner in 54.5 percent of audited tenders, against 41.7 percent (p = 0.01). Both checks were reproduced on 5 to 7 November 2026. The audit rate may be partly mechanical, because DASU's risk indicators can flag repeat winners, so the conditional finding rate is the stronger evidence.

## 7.5 Two Buyers Worth an Audit

The buyer-side analysis flagged two buyers as examples, and we checked both against the records; both are leads for an auditor, not findings.

The first is the direct-award bypass with which this paper opened, at the education department of Marhanets city council (code 02142359, Dnipropetrovsk region). The first pass labeled it the Mykolaiv city education department (392.3 million real hryvnia, 82.0 percent direct), but the code belongs to Marhanets. Direct and negotiated awards make up 84.7 percent of its 419.6 million hryvnia of contract spending in 2018 to 2025, and the single direct contract of 233.2 million hryvnia in December 2023 to repair Lyceum No. 11 is 55.6 percent of everything it spent. The contractor, the construction firm BK Profizhytlobud (code 42459279), received another 190.1 million hryvnia in emergency direct contracts from the town's water utility that year. DASU found, and had corrected, a pricing violation in the lyceum contract, but no violation in the grounds for buying directly. Wartime rules allowed emergency works to be bought directly, so the contracts may be lawful.

The second is a case of staged rivals at the village council of Oliivka, Zhytomyr district (code 04348409). One pair of firms, VKF Urartu and PP Yevrobud-9, share an authorized signatory and met on 7 of the council's 90 contested lots in 2020 to 2021, about 24 times the national rate on contested lots. The first pass had put this at 5.77 percent of "duels," about 100 times the 0.06 percent baseline. The pair is not local to Oliivka: it bid together on 61 lots at 17 buyers, 16 of them in Zhytomyr region. And 92 percent of the council's procedures in 2018 to 2025 were direct or negotiated rather than open tenders, as first reported.

# 8. Linked Rivals: Competition Staged

## 8.1 Design

Turn now from buyers to bidders. Here the unit is a pair of firms that bid on the same lot at least three times between 31 December 2019 and 31 December 2022 in the competitive procedures, in hryvnia. There are 150,994 such pairs, and half of them met on five lots or fewer. Far from random, recurring co-bidders are tied by ownership much more often than chance allows. Among the 90,085 pairs whose two firms can both be found in the company register, 0.546 percent share an owner, against 0.022 percent of random pairs of firms (24.3 times; p = 1.5e-91). And pairs that share an owner are frequently alone on their lots: a median of 60 percent of their shared lots had only the two of them, against 15.4 percent for other pairs (p = 7.5e-18).

Our first test of these pairs pooled owners and signatories under an exact-name match. On that definition, 188 pairs share a registered owner name in the company register, and 19 of the 188 (10.1 percent) had both firms later named in the AMCU's bid-rigging decisions, against 1,821 of all 150,994 recurring pairs (1.2 percent, AMCU register load of 29 October 2026). That is 8.4 times as often (Fisher p = 3.0e-12), and in all 19 pairs both firms' first decisions came after the pair first bid together. On the register load of 9 November 2026 the base rate is 1.22 percent (1,843 pairs) and the ratio 8.3.

The rest of this section separates the kinds of link that the 188-pair set pools, for they mean different things. We link each pair in five ways: two firms share an owner when the same person is a founder or beneficial owner of both, and share a signatory when the same person is the registered signatory, usually the director, of both. A third link is a person who owns one firm and signs for the other. Two firms share a parent company when the same company is a founder of both. And they share a bid contact when, on at least one tender both firms bid on, they gave the same phone number or e-mail address. The first four links come from the company register as it stood on 29 September 2026; the last comes from the bids themselves. Person names count only if they appear on at most ten companies nationally, since a name on hundreds of companies is a common name rather than one person, and contacts used by more than five firms are dropped.

The outcome is the AMCU register, and we record whether both firms of a pair appear in it at all and, more strictly, whether they appear in the same decision. The comparison group is the 150,493 pairs with no link of any type. Because linked pairs could differ from unlinked pairs in how active they are, we also report Mantel-Haenszel risk ratios across five strata of shared lots (3, 4 to 5, 6 to 10, 11 to 30, and more than 30).

## 8.2 Results

Of the 150,994 recurring pairs, 501 have at least one link (Table 7). Among unlinked pairs, both firms were named in some AMCU decision in 1.19 percent of cases and in the same decision in 0.34 percent (506 of 150,493). Among linked pairs the rates are 10.2 and 9.2 percent (46 of 501). Of the two, the difference between "any decision" and "the same decision" is the more telling. When two unlinked firms have both been sanctioned, it is usually for different cases—only 506 of the 1,792 such pairs were named together—whereas when two linked firms have both been sanctioned, it is almost always together, in 46 of 51 pairs.

Table 7. Recurring co-bidding pairs named in AMCU bid-rigging decisions, by type of link

| Link between the two firms | Pairs | Both named in any decision | Both named in the same decision | Risk ratio, same decision (95% CI) |
|---|---|---|---|---|
| No link | 150,493 | 1,792 (1.19%) | 506 (0.34%) | reference |
| Any link | 501 | 51 (10.2%) | 46 (9.2%) | 26.7 (20.0 to 35.7) |
| Shared owner | 123 | 14 (11.4%) | 12 (9.8%) | 29.0 (16.8 to 50.2) |
| Owner of one, signatory of the other | 131 | 14 (10.7%) | 11 (8.4%) | 24.2 (13.6 to 43.0) |
| Shared signatory | 83 | 7 (8.4%) | 5 (6.0%) | 16.1 (6.8 to 38.0) |
| Signatory links only, no owner, parent or contact link | 51 | 0 (0.0%) | 0 (0.0%) | not estimable |
| Shared parent company | 9 | 2 (22.2%) | 2 (22.2%) | 65.5 (18.4 to 233.0) |
| Shared bid contact | 318 | 35 (11.0%) | 33 (10.4%) | 30.4 (21.8 to 42.4) |
| Bid contact only, no register link | 306 | 32 (10.5%) | 30 (9.8%) | 29.2 (20.5 to 41.4) |
| All pairs | 150,994 | 1,843 (1.22%) | 552 (0.37%) | |

Notes: Pairs of firms that bid on the same lot at least three times between 31 December 2019 and 31 December 2022. Link types overlap (Appendix Table B2), so the link rows do not add up. Register links use the EDR snapshot of 29 September 2026, with person names on at most ten companies nationally; bid contacts exclude phone numbers and e-mail addresses used by more than five firms. AMCU register load of 9 November 2026 (decisions to 29 October 2026); a decision is identified by its number (without "№" and spaces) and date. Risk ratios are Mantel-Haenszel estimates against unlinked pairs across five strata of shared lots, with Greenland-Robins intervals, except the "contact only" row, which is a crude ratio with a log-scale interval. Fisher exact tests against unlinked pairs give p < 0.001 in every row except the shared parent company for any decision (p = 0.005) and the signatory-only row (p = 1.0).

Source: authors' calculations from Prozorro bids, the company register (Ministry of Justice of Ukraine, 2026) and the AMCU register (Antimonopoly Committee of Ukraine, 2026).

Owners and contacts carry the result (Figure 2): shared owners and shared bid contacts each put roughly one pair in ten into the same decision. The shared-signatory row looks similar, yet its result comes entirely from pairs that are also linked another way. Fifty-one pairs are linked only through a signatory: 19 with the signatory link alone, and 32 where the same person also signs for both and owns one. None of those 51 had both firms named, in any decision or in the same decision (95 percent upper bound 7.0 percent), although in 7 of them one firm was named. At the unlinked rate we would expect 0.17 such pairs, so the zero is what unlinked pairs produce; at the shared-owner rate, the chance of a zero is 0.5 percent. A shared director on its own, then, does not distinguish these pairs from unlinked ones in our sample.

Most striking of all is the contact link, which forms the largest group—and almost all of it, 306 of 318 pairs, is invisible in the company register. On paper, these firms share no owner; in their bids, they gave the same phone number or e-mail address.

![Figure 2. Linked rivals are named together in bid-rigging decisions far more often than unlinked rivals. Share of recurring co-bidding pairs (3+ shared lots, December 2019 to December 2022) in which both firms appear in the AMCU register (left) and in which both appear in the same decision (right), by type of link. Bars are 95% Wilson intervals; the open circle is the 150,493 unlinked pairs. Link types overlap.](figures/figure2_linked_rivals.png)

Activity does not explain the result. Stratifying by shared lots barely changes the ratios (crude 27.3 for any link and the same decision, stratified 26.7), and the median linked pair met on five lots, the same as the median unlinked pair.

An earlier analysis of ours built pairs from all lots in 2020 to April 2026, not only the 2019 to 2022 recurring pairs, and found the same pattern for contacts on any decision. There, 20.4 percent of contact-linked company pairs had both firms named, against 1.1 percent of unlinked company pairs (p = 3e-28). The rates were 13.3 against 0.6 percent for pairs of a company and a sole trader, and 9.5 against 0.8 percent for pairs of sole traders. Those figures come from a different set of pairs and are not comparable with Table 7.

## 8.3 Same Decision, Same Tender, and Timing

Naming two firms in the same decision is close evidence that the regulator found them acting together; it is not proof that the decision concerns the lots on which we saw them meet. Fifty-four decisions name both firms of a linked pair. The register lists firms and decisions but not tenders, and we have not read the decision texts, so for none of the 54 have we established that the decision concerns a tender the pair contested. Every one of the 54 decisions is dated after the pair's first shared tender, which fits but does not prove it. A checklist of the 54 decisions, with each pair's shared tender identifiers, is ready for a reader of the decision texts.

No decision came before the bidding: all 552 pairs named in a common decision were named after their first joint bid, and none had been named before. For the 46 linked pairs the median gap from first joint bid to decision is 1,418 days (interquartile range 1,307 to 1,721), almost four years. The order of events, however, differs by type of link. For the 33 contact-linked pairs named together, the shared contact appeared in a published bid before the decision in every case, and by the pair's first joint bid in 25 of them. Register links are different; we know them only from the company register of September 2026, which gives no date for when a person became a founder or signatory, and all 16 register-linked pairs named together were decided before that snapshot. For owners and signatories the association is therefore retrospective: pairs linked in the 2026 register were named together more often, but that does not show that the link existed, or could have been seen, before the decision.

## 8.4 Where Staged Competition Shows Up

The 188 recurring pairs that share an owner name in the register (pooling owners and signatories) bid together on 1,697 lots in 2020 to 2022 and on 30 since. Zhytomyr region, west of Kyiv, accounts for 15.4 percent of those lots against 3.6 percent of all lots, 4.3 times its normal weight; Donetsk is at 2.0 times and Dnipropetrovsk at 1.4 times. That pattern warrants a closer look, though it does not show that there is more corruption there, or that the war caused it.

In wartime, linked bidders concentrate in army clothing, kit, and supplies (3.4 times the rate of all industries) and in food (2.2 times). Firms the AMCU sanctioned keep winning in defense and security, at 2.6 times the all-industry rate, inside the three-year window in which the law bars them. Across all industries, 221 sanctioned firms won 1,700 lots within three years of one of their own decisions. Since 2020, however, a firm can show it has "self-cleaned," and simplified purchases do not apply the full grounds, so this is a list to check, not a list of breaches.

The criminal courts, by contrast, show no such concentration. Four of the 367 firms in the 188 owner-sharing pairs appear in procurement convictions (1.09 percent), against 0.95 percent of all pair firms.

## 8.5 What Could Explain the Association

The strongest alternative explanation is that the regulator finds what it can prove, and our data cannot rule it out. Common owners and shared contact details are exactly the kind of evidence a competition authority can use to prove coordination, so linked firms that collude are plausibly easier to catch than unlinked firms that collude. The association in Table 7 is therefore some mixture of linked rivals colluding more and linked colluders being caught more often, and the same-decision result does not separate the two. What it does establish is that, among recurring rivals, the links mark the pairs in which the regulator has in fact found collusion.

Name collisions cannot produce the result. If links were collisions between unrelated people with the same name, they would dilute the association, not create it, and the ten-company cap removes the commonest names. Legitimate corporate groups are a more serious concern, for related firms sometimes bid in the same tender for ordinary reasons, and some groups run subsidiaries that each bid; whether two related firms that both bid commit an offense is a legal question we do not settle. What the register shows is that the AMCU found such pairs liable at a much higher rate than other recurring rivals—and that nine in ten linked pairs were never named.

Coverage also limits the register links, which cannot be observed for the 59,830 pairs that include a sole trader, because sole traders cannot be joined to the company register, while bid contacts can. The register link rates are therefore lower bounds on how often recurring rivals are related.

# 9. Checking at Scale: What We Modeled and How Well It Worked

Patterns help no one unless they can be checked on every tender and every firm. Three models and several rules turn these records into such checks, and each was tested on data it never saw. A ROC AUC of 0.5 is a coin flip and 1 is perfect; Table 8 summarizes them.

Table 8. Models and screens, each tested on data it did not see

| Task | Method | Test design | Result |
|---|---|---|---|
| Reading DASU's audit conclusions and assigning violation codes | Text turned into numbers by TF-IDF over words, word pairs and 3 to 5 letter fragments, then one logistic regression per code (18 codes) | Trained on 9,264 conclusions before 1 Oct 2023, tested on 2,038 after | ROC AUC 0.987; at a 0.5 threshold it finds 85.6% of violations, 82.1% of its codes are right, false alarms 1.6%, F1 0.838 |
| Who wins a lot | Logistic regression on price position, track record with the buyer, firm size and number of bidders | Trained on pre-war bids, tested on 817,284 wartime bids | ROC AUC 0.841; price position alone 0.795 (uses information known only after bidding) |
| Who the AMCU sanctions next (firms in recurring pairs) | Logistic regression on pair features; a firm's score is its highest pair score | Firm-partitioned 60/20/20 split, 3,956 test firms, base rate 17.6% | ROC AUC 0.752; of the top 10% flagged, 48.5% were later sanctioned (192 of 396), 2.8 times the base rate |
| Firm-level screen for future AMCU findings (project screening pipeline) | Ensemble of tree and graph models | Fit on 2018 to 2020 origins, tested at the 31 Dec 2022 origin, 60,993 firms, base rate 2.89% | Average precision 0.101 (0.090 to 0.115), 3.5 times the base rate; activity counts alone 2.4 times |
| Company review score, first version | Rule-based score from ten signals | Signals before 2023, 46,562 firms | Failed: ROC AUC 0.558, below firm size alone (0.634) |
| Detecting surprise awards that DASU later found unlawful | The winner model used as a detector | DASU award findings | Failed: ROC AUC 0.467. For unlawful rejection the simple rule "the cheapest bid lost" carries the signal (recall 99.0%, 2.0 times) |

Notes: Authors' calculations (November 2026). The firm-level screen's results come from the screening pipeline's own report and were audited rather than re-run: the audit reproduced its population to within 5 firms (60,998 against 60,993) and confirmed that every reported metric is arithmetically consistent with its counts (756 identities checked, no failures).

In October 2024 DASU stopped attaching violation codes to its conclusions; the coder in the first row has since assigned a code to 9,726 of the 10,736 conclusions that had none. The winner model explains awards; it is not a pre-bid tool, because whether a bid ended up lowest is known only after bidding. The AMCU forecast mostly tracks firm size, so it is a triage tool rather than a detector.

The firm-level screen corresponds to something outside the enforcement record. Among firms the AMCU never named, its top-scored decile is about six times as interlinked by ownership as the middle of the distribution at a name cap of 20 or 50 companies, and 2.2 to 3.2 times at the stricter cap of 10. It finds firms that later draw sanctions, but not firms that win at higher prices: the median winning bid is 96 to 97 percent of the budget in every score decile except the lowest.

Some approaches did not work at all: the classic bid-rigging screens of the auction literature carry almost no signal in Prozorro's open auctions (0.87 to 1.23 times the base rate). Within-lot dispersion and the timing of submissions are produced by the open auction itself, in which bidders see the current best price and revise, so they say little about intent.

# 10. Who Would Use These Checks

The checks above concern companies and buyers, and each is a reason to look, not proof; Table 9 lists who would use each and the evidence behind it. These are back-tested signals from historical data, not measured savings; no customer has used the checks yet, and a paid pilot would measure losses avoided and bids saved.

Table 9. Who would use each check, and the evidence behind it

| User | Check | Evidence | Population and period |
|---|---|---|---|
| Lenders and guarantors | Counterparty check: could this company's public-contract revenue collapse next year? | 57% (57.2%) of company-years in the top 10% risk band lost 80% or more of their public-contract revenue the next year, against 25% (25.3%) of all | Back-test: model fitted on 2017 to 2022, applied once to 2023 to 2024 (ROC AUC 0.736); 3,945 high-band of 39,441 company-years |
| Bidders | Bid or no bid: how often does the cheapest bid lose at this buyer? | Across all lots, the cheapest bid lost 34% of the time (33.5%) when the buyer had never awarded the firm a contract, against 15% (15.2%) for a firm it had | 220,511 and 165,615 lots, 2019 to 2026; descriptive, no bandwidth, price quotations excluded; a different measure from Section 6 |
| Investors | Due-diligence report | After a public AMCU bid-rigging decision, 55% (55.1%) of company-years saw public-contract revenue fall 80% or more the next year, against 29% (29.2%) | 1,111 company-years (683 companies), 2017 to 2024; association, not a forecast; part of the collapse is the sanction itself |
| Insurers | Underwriting flag for legal risk | Of rival pairs sharing an owner, both firms were later sanctioned by the AMCU 8.4 times as often (10.1% against 1.2%). Separating link types, pairs linked by an owner or a contact were named in the same decision in 9.2% of cases, against 0.34% | 188 pairs among 150,994 recurring pairs, 2019 to 2022 bidding (Section 8); retrospective for register links |

Notes: Authors' calculations (30 November 2026) for the first three rows; Table 7 for the fourth. A revenue collapse is not a default or a credit loss, and some collapses are benign.

# 11. What We Would Tell the AMCU and DASU

Our recommendations follow from where the evidence is strongest. The AMCU should check the bidders before the award, for shared owners, phone numbers, and e-mail addresses between rivals are cheap to check on every tender, and the contact check sees links the company register does not. Direct awards should be reviewed against peers, but carefully: a buyer should be compared with itself over time, with utilities left out, because most of the direct-award gap is between buyers. And when DASU audits a procurement, it should ask whether the winning bid met the rules, not only whether rivals were rejected, since its own finding that the winning bid should have been rejected is where favored suppliers stand out.

Two changes to what is published would make these checks sharper. A reason code should be published with every rejection of a best-ranked bid, so that anyone can measure which grounds drive the outsider gap; and the AMCU should publish the tender identifiers each of its decisions concerns, so that the bidder-side test can move from the firm to the tender. In every case, a flag is a reason to look closer, never proof.

# 12. Robustness

The estimate of the buyer's decision holds across bandwidths from 1 to 10 percent (21.1 to 22.8 points), in a simple difference of means within 1 percent (22.7), and for the outcome "the cheapest bid lost" (21.6) as well as "was disqualified" (21.5). It holds within firms (16.0) and within buyers (21.8), in every year from 2022 to 2025 (20.6 to 23.7), in 2026 tenders held out of the first estimate (19.2), and with sealed pre-auction bids as the running variable (14.8). False cutoffs show no jumps, and contests balance on either side of zero, and Figure 3 shows these estimates together.

![Figure 3. The outsider penalty across specifications. Difference in the fitted share of close contests in which the buyer disqualified the cheapest bid, outsider minus incumbent, with 95% intervals clustered by buyer. Main estimate: local linear, triangular kernel, 3.1-point bandwidth, tenders published 19 October 2022 to 31 December 2025, unless the label says otherwise. Fixed-effects rows compare contests within 1% of the tie. The placebo rows use either a contest between an experienced and an inexperienced outsider, or a false cutoff on one side of the tie. The dotted line marks our first estimate of 20.4 points.](figures/figure3_robustness.png)

The direct-award channel, by contrast, is the least robust result in the paper. Its gap falls from 1.49 times across buyers to 1.08 times within buyer, product division, and period, and reverses when utilities are included (Table 6).

On the bidders' side, the ratios are unchanged by stratifying on shared lots. With the earlier AMCU register load of 29 October 2026, the base rate for both firms named in any decision is 1.21 rather than 1.22 percent. The first, pooled set of 188 pairs gives 19 pairs named in any decision (10.1 percent, 8.3 times the base rate on the current register) and 17 in the same decision. Neither source of links carries the result alone: pairs linked only by a bid contact are named in the same decision at 9.8 percent (30 of 306), and pairs with a register link but no shared contact at 7.1 percent (13 of 183).

# 13. Limitations

Several limits bound everything above. First, we see published procurement only: Ukraine withholds some contracting from publication for national-security reasons during the war and has hidden some tenders after publication. Defense purchasing in our data is the published part, which may not be where the largest risks sit, so our results are conditional on what was published.

Second, the company register gives names, not people. The ten-company cap trades missed links—owners of many companies, or common names that do belong to the same person—for fewer false ones, and the screen's ownership test moves with the cap. The pair results are therefore a lower bound on how often recurring rivals are related. The register is also a current one rather than a historical one; we use it as it stood in September 2026, so the owner and signatory associations are retrospective. Contact links come from the bids themselves and do not have this problem.

Third, enforcement selects what it can prove. The AMCU register is the outcome on the bidder side and the source of the screen's labels, and it reflects where the regulator looked and what it could prove. Its enforcement fell to 199 decisions in 2022, against 662 in 2021, and it records firms and decisions but not tenders, so we can say that two linked firms were held liable in the same decision, not that the decision concerned the lots on which we saw them meet.

Fourth, the close-contest design has its own limits. Award history starts in February 2015, so a firm's first award from a buyer before then is invisible, and some firms we call outsiders had history with the buyer; that misclassification would bias the gap toward zero. The gap measures differential treatment, not differential error, and the complaint evidence on whether rejections were right comes from the first analysis and was not re-estimated in the rebuild. The estimate describes lots where an incumbent and an outsider were nearly tied; it does not describe lots where one firm was far cheaper, or lots with no outsider at all. Before 2022 the design is weaker because of sorting around the tie, and the pre-invasion estimate is descriptive.

Finally, not every result was checked twice. The buyer-side concentration figures and buyer-group results were not rechecked, the buyer-year count and start year need reconciling, and the real-terms values use a price deflator that is not in our warehouse. The outsider mechanisms in Table 5 come from the first analysis alone, and the firm-level screen in Table 8 was audited rather than re-run.

# 14. What the Records Tell Us about Corruption in Ukrainian Procurement

Neither half of this paper measures corruption directly, and we do not estimate how much of Ukrainian procurement is corrupt. What the linked records allow is narrower and, we think, more useful.

On the buyer's side, a buyer's relationship with a bidder changes how its compliance check treats the cheapest bid. In close wartime contests, the narrowly cheapest outsider was disqualified 35.1 percent of the time, against 14.6 percent for an incumbent (36.4 against 14.8 percent in our rebuild), and the same firm faces a 16-point gap depending on whether the buyer knows it. Across the whole buyer, local authorities concentrate spending far beyond their peers, and where the auditor examined a favored supplier's wins, it more often found that the winner should not have won. This is consistent with favoritism and equally with honest caution about unknown suppliers, and for any single tender the records cannot tell the two apart. What they can do is point to the decisions worth reviewing.

On the bidders' side, shared ownership among competing bidders gives investigators a concrete reason to examine a tender. Rival pairs that share a registered owner had both firms named in bid-rigging decisions 8.4 times as often as other recurring pairs, and rivals linked by an owner or a contact are named together in the same decision about 27 times as often. Yet links like these are also the kind of evidence a regulator can use to prove a case, so the result shows where enforced collusion is found, not how much collusion goes undetected. Nine in ten linked pairs were never named: some are legitimate groups, some may be collusion the regulator has not reached, and the records do not say which. The practical point is that shared contact details sat in the published bids years before the decisions, so a reviewer could have started from them.

Connecting Prozorro to ownership, contact, audit, and enforcement records, then, turns these patterns into named cases an investigator can open. Secret wartime defense purchases are not published, so they are not in these records. The inference ends in three places. It cannot establish prevalence, because published records select what we see and the regulator selects what it pursues. It cannot establish intent, because a rejection, a concentrated budget, or a shared phone number each has innocent explanations in individual cases. And it cannot reach the specific tender, because the register does not tie decisions to lots. Together, these findings identify where to look; they cannot estimate the nationwide prevalence of corruption.

# 15. Conclusion

We set out to ask whether Ukraine's public procurement is as competitive as it looks once the bid sheet is linked to the records behind it. Price usually decides, but not always, and the exceptions are systematic. Buyers disqualified a narrowly cheapest outsider 35.1 percent of the time against 14.6 percent for an incumbent, and most of that gap remains when the same firm is compared with itself. Local authorities steer more of their money to one supplier than their peers do, and the auditor finds more wrong where suppliers are favored. Recurring rivals that share an owner were named in bid-rigging decisions 8.4 times as often as other recurring rivals, and rivals that share an owner or a bid contact were named together in the same decision about 27 times as often, with the shared contacts sitting in the public record years before the decisions came.

None of this tells us how much corruption there is. Yet all of it comes from public data that anyone can link, and each result points to decisions, buyers, and pairs of firms that can be checked one by one. The Marhanets contract may well have been lawful; the point is that, read alone, its record gives no hint of where to begin asking. For a country rebuilding schools and water systems while at war, Ukraine and its partners would do well to consider not merely whether each purchase was published, but also who stood behind it.

# Data and code availability

All inputs are public: Prozorro's records (Prozorro, 2026), the company register (Ministry of Justice of Ukraine, 2026), the AMCU register (Antimonopoly Committee of Ukraine, 2026), DASU's monitoring conclusions (State Audit Service of Ukraine, 2026) and the court register (State Judicial Administration of Ukraine, 2026). The analysis code for this report is in the project repository, and Appendix A lists the warehouse tables and scripts behind each table and figure.

# Author contributions

Matthew R. MacFarlane built the Prozorro warehouse and the cartel-screening pipeline, and designed the close-contest study of outsiders and made its first estimate. Yu-Hsin Yeh carried out the buyer-side study of spending concentration and favored vendors, including the three channels and the two cases. Mark Crisci rebuilt the AMCU register and the company-register ownership data, audited the screening pipeline, checked the buyer-side study, built the independent close-contest rebuild, the linked-rival analysis and the models in Section 9, and wrote this report. All three presented the findings together.

# References

Antimonopoly Committee of Ukraine. (2026). [Register of business entities held liable for anticompetitive concerted actions in tenders, weekly snapshots, load of 9 November 2026] [Data set]. Open data portal of Ukraine.

Baránek, B., & Titl, V. (2024). The cost of favoritism in public procurement. *Journal of Law and Economics, 67*(2), 445–477. https://doi.org/10.1086/727793

Cabinet of Ministers of Ukraine. (2022). *Resolution No. 1178 of 12 October 2022 on the peculiarities of public procurement of goods, works and services for the period of martial law in Ukraine and within 90 days of its termination or cancellation* (as amended). https://zakon.rada.gov.ua/laws/show/1178-2022-п

Calonico, S., Cattaneo, M. D., & Titiunik, R. (2014). Robust nonparametric confidence intervals for regression-discontinuity designs. *Econometrica, 82*(6), 2295–2326. https://doi.org/10.3982/ECTA11757

Chassang, S., Kawai, K., Nakabayashi, J., & Ortner, J. (2022). Robust screens for noncompetitive bidding in procurement auctions. *Econometrica, 90*(1), 315–346. https://doi.org/10.3982/ECTA17155

Clark, R., Coviello, D., Gauthier, J.-F., & Shneyerov, A. (2018). Bid rigging and entry deterrence in public procurement: Evidence from an investigation into collusion and corruption in Quebec. *Journal of Law, Economics, and Organization, 34*(3), 301–363.

Conley, T. G., & Decarolis, F. (2016). Detecting bidders groups in collusive auctions. *American Economic Journal: Microeconomics, 8*(2), 1–38. https://doi.org/10.1257/mic.20130254

Coviello, D., Guglielmo, A., & Spagnolo, G. (2018). The effect of discretion on procurement performance. *Management Science, 64*(2), 715–738. https://doi.org/10.1287/mnsc.2016.2628

Fazekas, M., & Kocsis, G. (2020). Uncovering high-level corruption: Cross-national objective corruption risk indicators using public procurement data. *British Journal of Political Science, 50*(1), 155–164. https://doi.org/10.1017/S0007123417000461

Huber, M., & Imhof, D. (2019). Machine learning with screens for detecting bid-rigging cartels. *International Journal of Industrial Organization, 65*, 277–301. https://doi.org/10.1016/j.ijindorg.2019.04.002

Imhof, D., Karagök, Y., & Rutz, S. (2018). Screening for bid rigging: Does it work? *Journal of Competition Law & Economics, 14*(2), 235–261. https://doi.org/10.1093/joclec/nhy006

Kawai, K., & Nakabayashi, J. (2022). Detecting large-scale collusion in procurement auctions. *Journal of Political Economy, 130*(5), 1364–1411. https://doi.org/10.1086/718913

Kovalchuk, A., Kenny, C., & Snyder, M. (2019). *Examining the impact of e-procurement in Ukraine* (Working Paper No. 511). Center for Global Development.

Law of Ukraine No. 922-VIII "On Public Procurement" of 25 December 2015 (as amended; text of 24 August 2026 consulted). https://zakon.rada.gov.ua/laws/show/922-19

Law of Ukraine No. 2210-III "On Protection of Economic Competition" of 11 January 2001 (as amended).

McCrary, J. (2008). Manipulation of the running variable in the regression discontinuity design: A density test. *Journal of Econometrics, 142*(2), 698–714.

Ministry of Justice of Ukraine. (2026). [Unified State Register of Legal Entities, Individual Entrepreneurs and Public Organizations: founders, beneficial owners and signatories, snapshot of 29 September 2026] [Data set]. Open data portal of Ukraine.

OECD. (2025). *OECD peer reviews of competition law and policy: Ukraine 2025*. OECD Publishing.

Porter, R. H., & Zona, J. D. (1993). Detection of bid rigging in procurement auctions. *Journal of Political Economy, 101*(3), 518–538. https://doi.org/10.1086/261885

Prozorro. (2026). *Prozorro public API, version 2.5* [Data set]. https://public-api.prozorro.gov.ua/api/2.5

State Audit Service of Ukraine. (2026). [Procurement monitoring conclusions] [Data set].

State Judicial Administration of Ukraine. (2026). [Unified State Register of Court Decisions: criminal verdicts] [Data set].

Szucs, F. (2024). Discretion and favoritism in public procurement. *Journal of the European Economic Association, 22*(1), 117–160. https://doi.org/10.1093/jeea/jvad017

U.S. Department of Justice and Federal Trade Commission. (2010). *Horizontal merger guidelines*.

U.S. Department of Justice and Federal Trade Commission. (2023). *Merger guidelines*.

Wachs, J., & Kertész, J. (2019). A network approach to cartel detection in public auction markets. *Scientific Reports, 9*, 10818. https://doi.org/10.1038/s41598-019-47198-1

# Appendix A. Definitions and reproduction

Two warehouse tables were built for this report, both versioned in the project's development schema; nothing shared was modified. MC_PAPER_CONTESTS_V20261201 holds one row per lot with the two lowest bids, incumbency, experience and outcomes. MC_PAPER_PAIR_LINKS_V20261201 holds one row per recurring pair with its link types and AMCU outcomes (150,994 rows, one per pair). Table A1 lists the inputs and code behind each result. The scripts are in the project repository under analysis/studies/15_linked_records_paper, and their outputs under data/gold/paper.

Table A1. Inputs and code behind each table and figure

| Result | Script | Main inputs |
|---|---|---|
| Tables 3, 4 and B1; Figures 1 and 3 | outsider_contests.py | Bid table MC_BIDV2_BIDS_V20261130C (built 30 November 2026); tender table GOLD_FEATURE_ENRICHED_TENDERS |
| Within-firm and within-buyer estimates | outsider_firm_fe.py | MC_PAPER_CONTESTS_V20261201 |
| Link types and AMCU outcomes | linked_rivals.py | Pairs MC_COBID_RINGS_V20261029; company register MC_EDR_OWNERS_V20260929; bid contacts MC_BID_CONTACTS_V20261106; AMCU register MC_AMCU_DECISIONS_V20261109 |
| Table 7 and Figure 2 (corrected decision key, strata) | same_decision_key.py | MC_PAPER_PAIR_LINKS_V20261201; MC_AMCU_DECISIONS_V20261109 |
| Section 8.3 and Table B2 | link_timing.py | MC_PAPER_PAIR_LINKS_V20261201; MC_BID_CONTACTS_V20261106 |
| Raw rates, contest counts, decision checklist | reconcile.py | MC_PAPER_CONTESTS_V20261201; MC_PAPER_PAIR_LINKS_V20261201 |
| Table 2 and Section 7.4 | earlier project analyses | Lot-bid table MC_LOT_BIDS_V20261105 |
| Figures 1 to 4 | make_figures.py | Outputs of the scripts above; Figure 4 from the buyer-side analysis |

Sections 5, 7.4, 8.2 (the wider set of contact-linked pairs), 8.4, 9 and 10 draw on our earlier analyses of the same records, whose code and write-ups are in the same repository.

The decision key matters for the bidder-side counts. The register spells the issuing body several ways ("східного міжобласного тв", "східного мтв") and sometimes writes "№" before the number. A key of number, body and date split single decisions: it counted 3,499 decisions instead of 2,957, and missed one linked pair and twelve unlinked pairs named in the same decision. All decision counts in this report use number and date.

The name cap matters for the screen's ownership test. An earlier version of that test capped a name at 50 companies within the scored subset, which let common names through and understated its result by about half. Capping on national frequency removed the problem. We report caps of 10, 20 and 50 for that test because a strict cap also removes genuine owners of many companies.

For the close-contest estimates, the local linear regression is fitted separately on each side of zero with weights 1 − |x|/h. The variance of the difference in intercepts sums, over buyers, the squared difference of each buyer's influence on the two intercepts, with a small-sample factor G/(G − 1). The fixed-effects estimates regress the disqualification indicator on an indicator that the outsider holds the cheapest bid, after removing firm or buyer means, within 1% of the tie, using only firms or buyers observed on both sides.

# Appendix B. Additional tables

Table B1. The outsider penalty by subgroup (cheapest bid disqualified, fitted rates at the tie, bandwidth 3.1%, Resolution 1178 period unless stated)

| Subgroup | Incumbent cheapest (%) | Outsider cheapest (%) | Difference (points) | 95% CI |
|---|---|---|---|---|
| Published Oct to Dec 2022 | 12.5 | 36.2 | 23.7 | 20.4 to 27.0 |
| 2023 | 13.6 | 35.3 | 21.7 | 19.8 to 23.6 |
| 2024 | 15.9 | 36.5 | 20.6 | 19.0 to 22.2 |
| 2025 | 15.4 | 37.1 | 21.7 | 20.0 to 23.4 |
| Open tenders | 14.9 | 37.4 | 22.5 | 21.4 to 23.6 |
| Simplified procurement | 14.2 | 29.9 | 15.7 | 12.7 to 18.6 |
| Two bids | 12.1 | 38.8 | 26.7 | 25.4 to 28.1 |
| Three or four bids | 17.5 | 34.3 | 16.8 | 15.3 to 18.3 |
| Five or more bids | 18.8 | 32.4 | 13.6 | 10.9 to 16.3 |
| Outsider with no earlier award anywhere | 18.7 | 41.7 | 23.0 | 18.0 to 28.1 |
| Outsider with 1 to 9 earlier awards | 17.7 | 41.4 | 23.7 | 20.5 to 26.8 |
| Outsider with 10 to 99 earlier awards | 16.7 | 38.6 | 21.9 | 20.2 to 23.7 |
| Outsider with 100 or more earlier awards | 12.7 | 34.1 | 21.3 | 20.1 to 22.6 |
| Same firm (firm fixed effects, within 1%) | | | 16.0 | 15.0 to 17.0 |
| Same buyer (buyer fixed effects, within 1%) | | | 21.8 | 20.8 to 22.8 |
| Sealed bids as running variable, 2025 tenders | 18.3 | 33.1 | 14.8 | 10.9 to 18.7 |
| Sealed bids as running variable, 2026 tenders | 21.4 | 31.8 | 10.3 | 6.5 to 14.1 |
| Before the invasion, Apr 2020 to Feb 2022 (descriptive) | 12.9 | 40.2 | 27.3 | 25.9 to 28.6 |
| Invasion to Resolution 1178, Feb to Oct 2022 | 14.6 | 40.4 | 25.8 | 22.8 to 28.8 |
| Published Jan to Sep 2026 | 16.3 | 35.5 | 19.2 | 17.1 to 21.2 |
| Placebo: experienced against inexperienced outsider | 33.0 | 35.4 | 2.4 | −0.9 to 5.7 |
| Placebo cutoff at −6% | 19.5 | 19.9 | 0.4 | −3.0 to 3.8 |
| Placebo cutoff at −4% | 18.1 | 18.3 | 0.2 | −2.7 to 3.1 |
| Placebo cutoff at +4% | 49.7 | 47.8 | −1.9 | −5.4 to 1.6 |
| Placebo cutoff at +6% | 50.4 | 49.2 | −1.2 | −5.1 to 2.7 |

Notes: Same estimator as Table 4. Experience counts earlier awards from any buyer by any procedure. In the experience placebo, "incumbent cheapest" is the experienced outsider (10+ earlier awards) and "outsider cheapest" the inexperienced one (at most two). Placebo cutoffs use data from one side of the true cutoff only. Sealed-bid rows use contests where both sealed prices are published (19,443 contests in 2025). Source: authors' calculations from Prozorro records.

Table B2. How the link types overlap among the 501 linked pairs

| Shared owner | Shared signatory | Owner of one, signatory of other | Shared parent | Shared bid contact | Pairs | Both named | Same decision |
|---|---|---|---|---|---|---|---|
| | | | | yes | 306 | 32 | 30 |
| yes | | yes | | | 51 | 4 | 4 |
| yes | | | | | 33 | 3 | 3 |
| | yes | yes | | | 32 | 0 | 0 |
| yes | yes | yes | | | 25 | 6 | 4 |
| | yes | | | | 19 | 0 | 0 |
| | | yes | | | 15 | 3 | 2 |
| yes | | yes | | yes | 4 | 1 | 1 |
| Other combinations | | | | | 16 | 2 | 2 |

Notes: Each row is one combination of link types. "Other combinations" groups twelve rarer combinations. Same decision on the corrected key (number and date). Source: authors' calculations.

# Appendix C. Status of each result

Table C1. Where each result comes from, and whether it was checked twice

| Part of the report | Analysis | Status in this report |
|---|---|---|
| Record linkage and the warehouse tables for this report | This report (Appendix A) | Reproduced |
| Prozorro warehouse and bulk extract | Project warehouse | Used as input |
| Outsider gap, first estimate | First analysis (27 September 2026) | Not re-run; agrees with the rebuild within its interval (Table 4) |
| Outsider gap, mechanisms and costs | First analysis | Not re-estimated (Table 5) |
| Outsider gap, rebuild | This report | Reproduced (Section 6) |
| Price and familiarity; winner model | Earlier analyses, November 2026 | Reproduced (Sections 5 and 9) |
| Buyer concentration and buyer groups | Buyer-side analysis | Not rechecked (Sections 7.1 and 7.2) |
| Three channels and two example buyers | Buyer-side analysis, rechecked 17 November 2026 | Rechecked or first pass, as marked (Table 6, Section 7.5) |
| Favored suppliers, DASU findings and procurement officers | Earlier analyses, 5 to 7 November 2026 | Reproduced (Section 7.4) |
| Linked rivals by link type, timing and decisions | This report | Reproduced (Section 8) |
| Shared owners among co-bidders, contacts, regions, industries, courts | Earlier analyses | Reproduced (Section 8) |
| DASU coder, AMCU forecast, review score, surprise-award detector | Earlier analyses | Reproduced (Section 9) |
| Firm-level cartel screen | Project screening pipeline | Audited, not re-run (Section 9) |
| Practical uses | Earlier analysis, 30 November 2026 | Reproduced (Section 10) |
