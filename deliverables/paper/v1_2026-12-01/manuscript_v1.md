---
title: "Familiar Winners and Linked Rivals: What Linked Public Records Show About Competition in Ukraine's Public Procurement"
authors: "Mark Crisci (corresponding author); Matthew R. MacFarlane; further authors to be agreed by the team"
status: "Draft v1, 1 December 2026. For the author team only; not for circulation or submission."
---

# Abstract

Ukraine publishes every bid in its public tenders through Prozorro, but a bid sheet shows prices, not relationships. We ask whether linking those bids to each buyer's award history, the company register and the competition authority's decisions reveals competition that is less independent than the bid sheet suggests. On the buyer's side, we study close contests in which the two lowest bids, a few percent apart, come from a firm the buyer has paid before and a firm it has not. Between October 2022 and December 2025 the cheapest bid was disqualified in 36.4% of such contests when it came from the outsider and in 14.8% when it came from the incumbent, a gap of 21.5 percentage points (95% CI 20.5 to 22.6; 122,321 contests). The same firm faces a 16.0-point gap depending on whether it is the buyer's incumbent. On the bidders' side, among 150,994 pairs of firms that met on the same lot at least three times in 2020 to 2022, pairs that shared an owner or a bid contact were named together in the same bid-rigging decision of the Antimonopoly Committee 27 times as often as unlinked pairs (9.0% against 0.33%), and every such decision came after the pair first bid together. Neither result measures how much corruption there is. They show where award decisions and bidder independence depart from what the bid sheet implies, and where enforcement has already found collusion.

**Keywords:** public procurement; favoritism; bid rigging; record linkage; Ukraine; Prozorro

**JEL codes:** H57, D73, L41, K21

# 1. Introduction

When a Ukrainian hospital, school or military unit buys something through Prozorro, every bid is published. Anyone can see who bid, at what price, and which bid won. That transparency is the reason the system exists, and it is also its limit. A bid sheet records prices and outcomes. It does not record that the winner has supplied this buyer for six years, that the cheaper loser had never sold to it, or that two "competing" bidders are owned by the same person and submitted their bids from the same phone number. Each of those facts sits in a different public record.

This paper asks one question: does linking Prozorro's bid records to each buyer's award history, the company register and the competition authority's decisions show competition that is less independent than the bid sheet suggests? Competition can fail in two places, and we study both. The buyer can treat bids differently depending on who submitted them, so that price decides less than the rules say it should. The bidders can be connected, so that a lot that appears to have three competitors really has one interest behind several bids. The first is visible only once a bid is linked to the buyer's history with the bidder. The second is visible only once bidders are linked to the register and to the contact details they gave in their bids, and it can be checked against the regulator's later decisions.

On the buyer's side we compare close contests. In a price-only tender the buyer examines the cheapest bid first and must award it unless it fails the tender's requirements. We take lots in which the two lowest bids are within a few percent of each other and exactly one of the two firms has been paid by this buyer before. Whether the incumbent or the outsider ends up cheapest by a sliver says little about either firm, so the comparison isolates how the buyer treats the cheapest bid depending on who submitted it. In the period governed by the wartime procurement rules (19 October 2022 to 31 December 2025), the cheapest bid was disqualified 36.4% of the time when it came from the outsider and 14.8% of the time when it came from the incumbent. The gap is 21.5 percentage points (95% confidence interval 20.5 to 22.6). Within 1% of the tie, where the simple gap is 22.7 points, it shrinks to 16.0 points when we compare the same firm in contests where it is the incumbent with contests where it is the outsider, so about 70% of the gap is not explained by which firms tend to be outsiders. It does not shrink for outsiders with a long record of winning elsewhere, and it is present in 2026 tenders published after the original estimate was made.

One of us (MacFarlane) first estimated this comparison in a separate study and found a gap of 20.4 points (18.9 to 21.6). We rebuilt it from different code and a different build of the bid data, and we report both. The two estimates agree within their confidence intervals.

On the bidders' side we take every pair of firms that met on the same lot at least three times between December 2019 and December 2022, 150,994 pairs in all, and link each pair through three kinds of record: the company register's founders and beneficial owners, its registered signatories, and the phone numbers and e-mail addresses the firms gave in their bids. We then ask whether both firms were later named by the Antimonopoly Committee of Ukraine (AMCU) for distorting tender results, and whether they were named in the same decision. Of the 501 pairs with any link, 9.0% were named together in a single decision, against 0.33% of the 150,493 unlinked pairs. Accounting for how often each pair met, the ratio is 26.8 (20.0 to 35.9). Shared owners and shared bid contacts carry this result. A shared signatory on its own does not: none of the 51 pairs whose links all run through a signatory was named. In all 539 pairs named together, the decision came after the pair first bid together, a median of almost four years later for the linked pairs.

These are the two halves of the answer, and they have different evidentiary weight. The buyer-side gap is a measured difference in how an award decision treats two kinds of firm, but it is not a measure of bribery. Some of it may reflect a buyer's legitimate caution about a supplier it does not know. The bidder-side result ties linked rivals to the regulator's own findings of collusion, but it inherits whatever the regulator chose to investigate. Section 10 sets out what each result lets us say about corruption and where that inference ends.

We make three contributions. First, we measure buyer-side favoritism at the point where Ukrainian law says price should decide, in a design that compares the same buyers and the same firms on either side of a price tie, and we reproduce the estimate independently. Second, we separate types of identity link that are usually pooled and test them against whether two firms were named in the same enforcement decision, not merely whether both were ever sanctioned. Third, we show the order of events: the links were in the public record years before the regulator acted. We also report where the record did not help. The classic bid-rigging screens from the auction literature carry almost no signal in Prozorro's open auctions, and a firm-level screen built from these records finds firms that later draw sanctions, but not firms that win at higher prices.

Section 2 explains how a Prozorro tender works. Section 3 places the paper in the literature. Section 4 describes the data and how the records are linked. Sections 5 and 6 present the buyer-side and bidder-side results, Section 7 asks what the record showed before the regulator acted, Section 8 collects the robustness checks, Section 9 states the limitations, Section 10 discusses what the results say about corruption, and Section 11 concludes.

# 2. How a Prozorro tender works

Prozorro is Ukraine's electronic procurement system. Public buyers (ministries, municipalities, hospitals, schools, state companies and military units) publish their tenders on it, and bidders submit through commercial marketplaces connected to the central database. Everything we use comes from the public record of that database.

**A tender and its lots.** A buyer announces what it wants to buy, the expected value (the budget) and the deadline for bids. A tender can be split into lots, each of which is evaluated and awarded separately, so a lot is the unit of competition: one lot, one set of bids, one winner. Small purchases use simplified procurement; larger ones use open tenders. Since 19 October 2022 most open tenders have run under the "peculiarities" approved by Cabinet of Ministers Resolution No. 1178 for the period of martial law (Cabinet of Ministers of Ukraine, 2022). The procedures we study award on price alone: the buyer's notice names price as the only evaluation criterion.

**Bidding.** Bids are sealed until the deadline. In open procedures an electronic reverse auction then runs, in which bidders see the current best price, without the bidders' names, and may lower their own (Law of Ukraine No. 922-VIII, art. 29). The system ranks the final prices.

**The award decision.** This is the step that matters for the buyer-side half of the paper. The system does not award the contract. After the ranking, the buyer examines the best-ranked bid for compliance with the tender documentation, normally within five working days, extendable to twenty (art. 29(9) and 29(10)). The examination is done by the buyer's authorized person, an employee designated as responsible for the buyer's procurement (art. 1). If the buyer rejects the bid, it moves to the next bid in the ranking (art. 29(11)). A rejection is published as an "unsuccessful" award on the cheapest bid, and a rejected bidder can complain to the AMCU, which also serves as the procurement review body. In a price-only lot, then, the buyer cannot choose a more expensive bid over a cheaper one by preference. It can do so only by finding the cheaper bid non-compliant.

**Bid rigging and the regulator.** The AMCU and its regional offices investigate anticompetitive concerted actions that distort the results of tenders, an offence under article 6(2)(4) and article 50(1) of the Law on Protection of Economic Competition. The AMCU told the 2025 peer review of Ukrainian competition policy by the Organisation for Economic Co-operation and Development (OECD) that 99% of its cartel investigations are bid-rigging cases, investigated by its regional offices (OECD, 2025). A finding has a direct procurement consequence: a buyer must reject a bidder that was held liable for such an offence within the previous three years (Law No. 922-VIII, art. 17(1)(4); the same ground appears in Resolution No. 1178). The AMCU publishes the firms it has found liable as an open register.

**What the bid sheet shows, and what it does not.** A bid sheet lists, for each lot, the bidders' identification codes, their prices, the status of each bid and the award decisions. It does not show whether a bidder has sold to this buyer before, which requires the buyer's full award history across every procedure, including direct contracts that never appear on a competitive bid sheet. It does not show who owns or signs for each bidder, which is in the state register of companies (the Unified State Register, EDR). It does not compare the contact details bidders give, which sit in the bid documents. And it does not show whether the regulator later sanctioned the bidders. Table 1 lists the records we link and the question each one answers.

Table 1. The records linked in this paper

| Record | What it adds to the bid sheet | Coverage used | Link key |
|---|---|---|---|
| Prozorro bids and award decisions | Prices, bid status, which bid was rejected or awarded, and when | 6,154,661 bids in 2,744,877 tenders published 1 Jan 2020 to 26 Nov 2026 | Tender, lot and bid identifiers |
| Prozorro tender table, every procedure | Each buyer's award history, including direct contracts | 28,753,062 tenders, 27,028,363 with a recorded winner and award date (Feb 2015 to 17 Apr 2026) | Buyer and supplier codes |
| Company register (EDR) | Founders, beneficial owners and registered signatories of each company | 6,262,548 rows on 1,831,389 companies, snapshot of 29 Sep 2026 | Company code, then person name |
| Bid contact details | The phone number and e-mail address given in each bid | 2,386,909 tenders, Dec 2019 to Apr 2026 | Tender and bidder code |
| AMCU register of bid-rigging findings | Which firms were held liable, in which decision, on what date | 6,989 firm-decision rows, 3,499 decisions, 24 Apr 2018 to 29 Oct 2026 | Company or sole-trader code |

Notes: Counts are from the warehouse tables used in the analysis (Appendix A lists the tables and query identifiers). The company register identifies people by name only, so person links are matched on names and restricted to names that appear on at most ten companies nationally (Section 4). The AMCU register lists firms and decisions but not the tenders a decision concerns.

# 3. Related work

**Favoritism and discretion in procurement.** A large literature asks whether giving buyers discretion helps them use what they know about suppliers or helps them favor suppliers they like. Coviello, Guglielmo and Spagnolo (2018) find, for Italian public works, that more discretion raises the probability that the same firm wins repeatedly without worsening observed outcomes. Szucs (2024), for Hungary, finds that discretion raises prices and selects less productive contractors. Baránek and Titl (2024) find that favoritism toward politically connected firms in the Czech Republic raises prices by about 6% of estimated costs with no gain in quality. Fazekas and Kocsis (2020) build cross-national corruption-risk indicators from procurement records, single bidding chief among them. Our buyer-side design differs from these in where it looks. We do not compare procedures with more and less discretion; we look inside the one step where Ukrainian law leaves the buyer discretion even in a price-only tender, the compliance check of the cheapest bid, and compare how that check treats incumbents and outsiders when their prices are almost the same.

**Detecting collusion.** The empirical collusion literature tests bidding patterns against what competition would produce. Porter and Zona (1993) show that cartel members' losing bids in Long Island highway auctions were unrelated to cost in a way the low cartel bid was not. Conley and Decarolis (2016) detect coordinated entry and bidding in Italian average-bid auctions, validated against a court case. Kawai and Nakabayashi (2022) detect collusion in Japanese procurement from the pattern of rebids after a failed first round, and Chassang, Kawai, Nakabayashi and Ortner (2022) show that a missing mass of close losing bids is inconsistent with competition under weak assumptions. A second strand builds statistical screens from the distribution of bids: Imhof, Karagök and Rutz (2018) use dispersion screens that led the Swiss competition authority to open an investigation, and Huber and Imhof (2019) combine such screens with machine learning. Wachs and Kertész (2019) detect candidate cartels from the network of co-bidding firms. Clark, Coviello, Gauthier and Shneyerov (2018) estimate how prices and entry changed in Montreal after an investigation broke up collusion and corruption. Most of these methods use the bids themselves. Ours uses who the bidders are, and in the pair analysis the regulator's decisions serve as an external test rather than as a training label.

**Ukraine.** Kovalchuk, Kenny and Snyder (2019) evaluate the move to Prozorro and find some evidence of more bidders, savings and shorter contracting times. The OECD's 2025 peer review describes the AMCU's enforcement and its concentration on bid rigging (OECD, 2025). We are not aware of published work that links Prozorro award decisions to buyers' full award histories, or Prozorro bidders to the company register and the AMCU register, at the scale we do here.

**What this paper adds.** We bring the buyer's and the bidders' sides together in one market with the same linked records. On the buyer's side we measure the treatment of the cheapest bid where the rule says price decides, reproduce the estimate from independent code, and test it within firms. On the bidders' side we separate owners, signatories and bid contacts, and we test against whether two firms were named in the same decision rather than whether both were ever sanctioned, which is a much weaker condition. We also report the order of events and what the records failed to predict.

# 4. Data

All data are public. We read Prozorro's records through a Snowflake warehouse built from the public interface (`public-api.prozorro.gov.ua`), refreshed nightly from its modification feed since November 2026. The company register and the AMCU register come from the Ukrainian open-data portal. Appendix A lists every table, script and query identifier.

**Bids.** We built the bid table from the raw tender documents rather than from a derived lot table, because we need each bid's own award decisions. The table holds every bid in the competitive procedures in tenders created from 1 January 2020: 6,154,661 bids in 2,744,877 tenders published up to 26 November 2026. For each bid it records the final price after any auction, the sealed price before the auction where the platform publishes it (from 2025), the bid's status, and whether the buyer issued it an active (winning) or unsuccessful (rejected) award decision. Award decisions carry their dates.

**Award histories.** Whether a firm is a buyer's incumbent depends on every earlier award, including direct contracts that have no bids. We take award histories from the tender table, which covers every procedure: 28,753,062 tenders, of which 27,028,363 carry a winner and an award date, from February 2015 to 17 April 2026, when the bulk extract was taken. For tenders after April 2026 we add the competitive awards recorded in the bid table.

**Company register.** The EDR snapshot of 29 September 2026 lists 6,262,548 founders, beneficial owners and registered signatories of 1,831,389 companies. The register names people but does not give them identifiers, so two different people with the same name look identical. We strip role words from names and keep a name only if it appears on at most ten companies nationally. Section 6 and the appendix explain this choice. Corporate founders (a company that founds another) are kept as a separate link type. Sole traders, who bid under a personal tax code, cannot be joined to the company register at all.

**Bid contacts.** Each bid carries the bidder's contact phone number and e-mail address. We normalize them and treat any phone number or address that appears on the bids of more than five different firms as belonging to an agent or accountant rather than to a firm, and drop it.

**The AMCU register.** The AMCU publishes its register of firms held liable for anticompetitive concerted actions in tenders as weekly spreadsheet snapshots. We merged every snapshot into one table of firm-decision rows and froze the load of 9 November 2026 for this paper: 6,989 rows naming 4,944 firms (2,037 of the rows are sole traders) in 3,499 decisions dated 24 April 2018 to 29 October 2026. A decision is identified by its number, the issuing body and its date. The register does not record which tender a decision concerns.

**Exclusions.** Under martial law some procurement is unpublished, and some previously published tenders have since been hidden. Our results describe published procurement only. Defense purchasing in particular is a selected sample of what the state buys.

# 5. The buyer's side: outsiders in close contests

## 5.1 Design

The unit is a lot of an open tender or simplified procurement that awards on price alone, in hryvnia, with a positive budget and at least two bids that reached evaluation, and on which the buyer made at least one award decision. Each firm has one bid on the lot. A contest is the two lowest final bids, from two different firms, with no tie at first or second place and a gap of at most 0.5 log points (about 65%). A firm is the buyer's incumbent if it received at least one award from this buyer, by any procedure, before the tender was published, and an outsider otherwise. We keep mixed contests, in which exactly one of the two lowest bidders is an incumbent.

The running variable is x = log(incumbent's price / outsider's price). When x is positive the outsider's bid is the cheaper of the two; when it is negative, the incumbent's is. The outcome is whether the cheapest bid received an unsuccessful award decision, that is, whether the buyer disqualified it. We estimate the difference at x = 0 with local linear regressions on each side, a triangular kernel and a bandwidth of 0.031 log points (about 3.1%). That is the bandwidth the original analysis chose by a mean-squared-error criterion, and we keep it so the two estimates are comparable; we also report bandwidths from 1% to 10%. Standard errors are clustered by buyer, and a buyer that appears on both sides contributes to the covariance of the two intercepts. Our intervals are conventional; we do not apply the bias correction of Calonico, Cattaneo and Titiunik (2014), and the stability of the estimate across bandwidths (Table 3) is our check on smoothing bias.

The logic is the same as in any close-contest comparison. Every lot in the sample has one incumbent and one outsider among its two cheapest bids. Near x = 0 their prices are almost identical, and which of the two ends up cheaper by a fraction of a percent says little about either firm or the lot. Comparing the disqualification rate of the cheapest bid just to the right of zero with the rate just to the left therefore compares the buyer's treatment of an outsider's cheapest bid with its treatment of an incumbent's, in otherwise similar contests. The comparison does not tell us whether a disqualified bid deserved it. Section 5.4 addresses what the gap can and cannot be attributed to.

The main sample is the period of Resolution No. 1178, tenders published from 19 October 2022 to 31 December 2025, which is the original study's main sample. We also report tenders published before the full-scale invasion (19 April 2020, the start of the amended procedures in the original study's period definitions, to 23 February 2022), the months between the invasion and the resolution, and tenders published from 1 January to 30 September 2026, which the original estimate could not have seen.

Table 2. Sample construction, lots by period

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

Notes: Lots of open tenders (procedure types aboveThreshold, aboveThresholdUA, aboveThresholdEU) and simplified procurements (belowThreshold) that award on price alone, in hryvnia, with a positive budget, counted by the tender's publication date. Evaluated bids are bids with status active or unsuccessful. Source: `outsider_contests.py`, table `MC_PAPER_CONTESTS_V20261201`.

## 5.2 Results

Figure 1 shows the main result. Just left of zero, where the incumbent's bid is narrowly the cheaper, buyers disqualify the cheapest bid about 15% of the time. Just right of zero, where the outsider's bid is narrowly the cheaper, they disqualify it about 36% of the time. The jump is 21.5 percentage points (95% CI 20.5 to 22.6), estimated from 66,494 contests at 10,527 buyers within the bandwidth (Table 3).

The rate on the left matters too. An incumbent's narrowly cheapest bid is rejected about one time in seven, so rejection is common even for familiar suppliers. What changes at zero is that the same narrow price advantage is about two and a half times as likely to be overturned when an outsider holds it.

Two consequences follow directly. When the outsider's cheapest bid is disqualified, the contract usually goes to the runner-up, which here is the incumbent: the runner-up is awarded the lot 25.2% of the time when the outsider was cheapest and 6.5% when the incumbent was, a jump of 18.7 points. And "the cheapest bid lost" and "the cheapest bid was disqualified" are nearly the same event in this sample (Table 3), because in a price-only lot the cheapest bid can lose only by being found non-compliant.

![Figure 1. The cheapest bid is disqualified far more often when it comes from the buyer's outsider. Close contests between a buyer's incumbent and an outsider, tenders published 19 October 2022 to 31 December 2025. Each point is the share of contests in a 0.5-point bin of the price gap in which the buyer disqualified the cheapest bid; point area is proportional to the number of contests. Left of zero the incumbent's bid is the cheaper; right of zero the outsider's is. Lines are weighted linear fits to the bins within 5 points of zero, for display; the estimate in the text and in Table 3 uses local linear regression with a triangular kernel and a 3.1-point bandwidth, with standard errors clustered by buyer.](figures/figure1_close_contests.png)

Table 3. Disqualification of the cheapest bid in close contests, Resolution 1178 period

| Outcome and specification | Incumbent cheapest (%) | Outsider cheapest (%) | Difference (points) | 95% CI | Contests (left / right) |
|---|---|---|---|---|---|
| Cheapest bid disqualified, bandwidth 3.1% (main) | 14.8 | 36.4 | 21.5 | 20.5 to 22.6 | 33,572 / 32,922 |
| Bandwidth 1% | 15.4 | 36.5 | 21.1 | 20.0 to 22.3 | 25,804 / 25,295 |
| Bandwidth 2% | 15.1 | 36.3 | 21.3 | 20.2 to 22.4 | 30,630 / 30,084 |
| Bandwidth 5% | 14.7 | 36.7 | 22.0 | 21.0 to 23.0 | 37,582 / 37,335 |
| Bandwidth 10% | 14.7 | 37.6 | 22.8 | 21.9 to 23.7 | 44,766 / 46,158 |
| Difference in means within 1% | 14.8 | 37.5 | 22.7 | 21.7 to 23.6 | 25,804 / 25,295 |
| Cheapest bid lost the lot, bandwidth 3.1% | 14.9 | 36.4 | 21.6 | 20.5 to 22.6 | 33,572 / 32,922 |
| Runner-up awarded the lot, bandwidth 3.1% | 6.5 | 25.2 | 18.7 | 17.8 to 19.6 | 33,572 / 32,922 |
| Original estimate (MacFarlane), bandwidth 3.1% | 14.6 | 35.1 | 20.4 | 18.9 to 21.6 | 34,020 / 34,150 |

Notes: Mixed contests in tenders published 19 October 2022 to 31 December 2025 (Table 2). Local linear regression on each side of a zero price gap, triangular kernel; percentages are the two intercepts. Standard errors clustered by buyer (10,527 buyers at the main bandwidth). The last row is the original study's estimate (run wbf_2026-09-27), made with different code from a separately built copy of the same public records; it is reported, not reproduced by us from its own inputs. Source: `outsider_contests.json`.

## 5.3 How the gap varies

The gap is stable across years: 23.7 points in the last months of 2022, 21.7 in 2023, 20.6 in 2024 and 21.7 in 2025 (Appendix Table B1). It is 22.5 points in open tenders and 15.7 points (12.7 to 18.6) in simplified procurements. It is largest when the two firms were the only bidders (26.7 points) and smaller with three or four bids (16.8) and five or more (13.6). With more bidders the buyer has more people watching its decision, more of whom can complain, and a rejection passes the lot to someone other than the incumbent more often; we cannot tell these explanations apart.

In tenders published in 2026, after the original estimate was made, the gap is 19.2 points (17.1 to 21.2). Before the full-scale invasion it is larger, 27.3 points, but the original study found that in those years firms sorted around the price tie in a way that violates the design, so we treat the pre-invasion number as descriptive only.

## 5.4 What could explain the gap

**Outsiders submit worse bids.** The obvious explanation is that firms new to a buyer are more likely to get the paperwork wrong, or are weaker firms. We test it three ways. First, we compare the same firm across contests. Within 1% of the tie the simple gap is 22.7 points; with fixed effects for the firm that holds the cheapest bid it is 16.0 points (15.0 to 17.0), estimated from 34,290 contests involving 3,698 firms seen both as an incumbent and as an outsider. Fixed differences between firms account for about 30% of the gap, and the remaining 16 points arise within firms, from the firm's relationship with the buyer. Second, if inexperience were the cause, experienced outsiders should be spared. They are not: outsiders with no earlier award anywhere face a gap of 23.0 points (18.0 to 28.1), and outsiders with a hundred or more earlier awards from other buyers face 21.3 points (20.1 to 22.6). Third, in contests between two outsiders, one experienced (ten or more earlier awards) and one not (at most two), the inexperienced firm's cheapest bid is disqualified only 2.4 points more often (−0.9 to 5.7). General inexperience produces a small gap at most. Being unknown to this buyer produces a large one.

**Firms manipulate which side of the tie they land on.** Final prices come out of a live auction, and a firm that knows it will be rejected might bid differently from one that expects to win. If firms sorted around the tie, the comparison would be contaminated. Three checks speak to this. We have not run the formal density test of McCrary (2008), but a simple count shows no bunching: the number of contests just either side of zero is balanced, 20,229 within half a percent on the incumbent's side and 20,152 on the outsider's. Placebo cutoffs at ±4% and ±6% of the price gap show no jumps (estimates between −1.9 and +0.4 points, all intervals covering zero). And when the running variable is the sealed bids submitted before the auction, which firms set without seeing their rivals, the gap is 14.8 points (10.9 to 18.7) for 2025 tenders, where sealed prices are published, and 10.3 points (6.5 to 14.1) in 2026. The sealed-bid gaps are smaller. Part of the difference is that the sealed ranking does not always survive the auction, which dilutes the comparison, and we do not separate that from any sorting in final prices.

**Some buyers reject more bids of every kind.** If outsiders concentrated at buyers who reject often, the gap could come from where outsiders bid. With buyer fixed effects within 1% of the tie the gap is 21.8 points (20.8 to 22.8), so it arises within buyers.

**The rejections were justified.** Nothing in our data says whether a disqualification was legally right. The original study looked at the complaints rejected bidders file with the AMCU: outsiders whose narrowly cheapest bid was rejected complained more often, and the AMCU upheld complaints from outsiders and incumbents at similar rates, about 43% to 46% (MacFarlane, unpublished; we have not reproduced this). A high upheld rate for both groups says many contested disqualifications were wrong, but a similar rate for both groups means the complaint record does not show outsiders' rejections to be more often wrong than incumbents'. We leave this as open.

## 5.5 What the gap shows

The gap shows that in Ukraine's price-only tenders, the buyer's compliance check treats a narrowly cheapest bid differently depending on whether the buyer has paid the bidder before, and that most of the difference survives comparing the same firm with itself. It does not show that the buyer was paid to reject the outsider. A buyer that has had a good experience with a supplier and none with a newcomer may read the newcomer's documents more strictly with no improper motive at all. The design rules out several mechanical explanations, but it cannot separate honest caution from favoritism. Both, however, defeat the purpose of a price-only rule, and both cost the buyer the price difference whenever a compliant outsider is rejected.

# 6. The bidders' side: linked rivals

## 6.1 Design

The unit is a pair of firms that bid on the same lot at least three times between 31 December 2019 and 31 December 2022 in the competitive procedures, in hryvnia. The pair table was built with the same population rules as the cartel-screening study's three-year window, and it contains 150,994 pairs; half of them met on five lots or fewer.

We link each pair in five ways and keep the links apart, because they mean different things:

- **Shared owner.** The same person is a founder or beneficial owner of both firms.
- **Shared signatory.** The same person is the registered signatory (usually the director) of both firms.
- **Owner of one, signatory of the other.** The same person owns one firm and signs for the other.
- **Shared parent company.** The same company is a founder of both firms.
- **Shared bid contact.** On at least one tender both firms bid on, they gave the same phone number or e-mail address.

The first four come from the company register, the last from the bids themselves. Person names count only if they appear on at most ten companies nationally. A name on hundreds of companies is a common name, not one person. An earlier ownership test in this project capped names within a scored subset instead of nationally, let common names through, and understated its result by about half (Appendix A). Agent contacts used by more than five firms are dropped.

The outcome is the AMCU register. We record whether both firms of a pair appear in it at all, and, more strictly, whether they appear in the same decision, defined by the decision's number, issuing body and date. The comparison group is the 150,493 pairs with no link of any type. Linked pairs could differ from unlinked pairs in how active they are, so we also report Mantel-Haenszel risk ratios across five strata of shared lots (3, 4 to 5, 6 to 10, 11 to 30, and more than 30).

## 6.2 Results

Of the 150,994 recurring pairs, 501 have at least one link (Table 4). Among unlinked pairs, both firms were named in some AMCU decision in 1.19% of cases and in the same decision in 0.33%. Among linked pairs the rates are 10.2% and 9.0%. The difference between "any decision" and "the same decision" is the more informative one. When two unlinked firms have both been sanctioned, it is usually for different cases: 494 of the 1,792 such pairs were named together. When two linked firms have both been sanctioned, it is almost always together: 45 of 51.

Table 4. Recurring co-bidding pairs named in AMCU bid-rigging decisions, by type of link

| Link between the two firms | Pairs | Both named in any decision | Both named in the same decision | Risk ratio, same decision (95% CI) |
|---|---|---|---|---|
| No link | 150,493 | 1,792 (1.19%) | 494 (0.33%) | reference |
| Any link | 501 | 51 (10.2%) | 45 (9.0%) | 26.8 (20.0 to 35.9) |
| Shared owner | 123 | 14 (11.4%) | 12 (9.8%) | 29.7 (17.2 to 51.4) |
| Owner of one, signatory of the other | 131 | 14 (10.7%) | 11 (8.4%) | 24.8 (13.9 to 44.1) |
| Shared signatory | 83 | 7 (8.4%) | 5 (6.0%) | 16.5 (7.0 to 39.0) |
| Signatory links only, no owner, parent or contact link | 51 | 0 (0.0%) | 0 (0.0%) | not estimable |
| Shared parent company | 9 | 2 (22.2%) | 2 (22.2%) | 67.0 (18.8 to 238.2) |
| Shared bid contact | 318 | 35 (11.0%) | 32 (10.1%) | 30.1 (21.5 to 42.3) |
| Bid contact only, no register link | 306 | 32 (10.5%) | 29 (9.5%) | 28.9 (20.2 to 41.3) |
| All pairs | 150,994 | 1,843 (1.22%) | 539 (0.36%) | |

Notes: Pairs of firms that bid on the same lot at least three times between 31 December 2019 and 31 December 2022. Link types overlap (Appendix Table B2), so rows other than "No link", "Any link" and "All pairs" do not add up. Register links use the EDR snapshot of 29 September 2026 with person names on at most ten companies nationally; bid contacts exclude phone numbers and e-mail addresses used by more than five firms. AMCU register load of 9 November 2026 (decisions to 29 October 2026). Risk ratios are Mantel-Haenszel estimates against unlinked pairs across five strata of shared lots, with Greenland-Robins intervals, except the two "only" rows, which are crude ratios with log-scale intervals. Fisher exact tests against unlinked pairs give p < 0.001 in every row except the shared parent company for any decision (p = 0.005) and the signatory-only row (p = 1.0). Source: `linked_rivals.py`, table `MC_PAPER_PAIR_LINKS_V20261201`.

The link types do not carry the result equally (Figure 2). Shared owners and shared bid contacts each put roughly one pair in ten into the same decision. The shared-signatory row looks similar, but the result comes entirely from pairs that are also linked another way. Of the 51 pairs whose links all run through a shared signatory, with no shared owner, parent company or bid contact (19 with the signatory link alone and 32 where the same person also signs for both and owns one), none was named. A shared director on its own does not distinguish these pairs from unlinked ones in our sample. The shared-contact link is the largest group, and almost all of it (306 of 318 pairs) is invisible in the company register. Firms that share no owner on paper still gave the same phone number or e-mail address in their bids.

![Figure 2. Linked rivals are named together in bid-rigging decisions far more often than unlinked rivals. Share of recurring co-bidding pairs (3+ shared lots, December 2019 to December 2022) in which both firms appear in the AMCU register (left) and in which both appear in the same decision (right), by type of link. Bars are 95% Wilson intervals; the open circle is the 150,493 unlinked pairs. Link types overlap.](figures/figure2_linked_rivals.png)

The result does not come from activity. Stratifying by shared lots barely changes the ratios (crude 27.4 for any link and the same decision, stratified 26.8), and the median linked pair met on five lots, the same as the median unlinked pair.

## 6.3 Same decision, same tender, and timing

Naming two firms in the same decision is close evidence that the regulator found them acting together. It is not proof that the decision concerns the lots on which we saw them meet. The AMCU register lists firms and decisions but not tenders, and the decision texts are not in our data. We therefore claim only that the two firms were held liable in the same case, not that they were held liable for the tenders in our sample.

The timing runs one way. All 539 pairs named in a common decision were named after their first joint bid; none had been named before. For the 45 linked pairs the median gap from first joint bid to the decision is 1,415 days (interquartile range 1,305 to 1,736), close to four years. For the 32 contact-linked pairs named together, the shared contact appeared in a bid before the decision in every case. The links were in the public record long before the regulator acted.

## 6.4 What could explain the association

**The regulator finds what it can prove.** This is the strongest alternative, and our data cannot rule it out. Common owners and shared contact details are exactly the kind of evidence a competition authority can use to prove coordination, so linked firms that collude are plausibly easier to catch than unlinked firms that collude. The association in Table 4 is therefore some mixture of "linked rivals collude more" and "linked colluders are more often caught", and the same-decision result does not separate the two. What it does establish is that, among recurring rivals, the links mark the pairs in which the regulator has in fact found collusion.

**Common names.** If links were name collisions between unrelated people, they would dilute the association, not create it. The ten-company cap removes the commonest names. In the ownership test of the firm-level screen (Appendix A), a looser cap let common names through and weakened the result, which is the pattern one expects if the cap removes noise.

**Legitimate groups.** Related firms sometimes bid in the same tender for ordinary reasons, and some corporate groups run subsidiaries that each bid. Whether two related firms that both bid commit an offence is a legal question we do not settle. The register shows that the AMCU found such pairs liable at a much higher rate than other recurring rivals, and nine in ten linked pairs were never named.

**Coverage.** Register links cannot be observed for the 59,830 pairs that include a sole trader, because sole traders cannot be joined to the company register. Bid contacts can. The register link rates are therefore lower bounds on how often recurring rivals are related.

# 7. What the record showed before the regulator acted

Section 6 showed that linked pairs were linked years before the AMCU named them. The cartel-screening study, one of the two projects this paper brings together, asked the firm-level version of the same question: can the procurement record rank firms by their chance of a later AMCU finding before the AMCU makes it? We summarize its results here with their validation status (Table 5), because they bound what the linked records can do.

The screen scores every active bidding firm at an origin date from its bidding in the previous three years, then waits for the register. At the 31 December 2022 origin, 60,993 firms were scored and 2.89% were later named. The best model, an ensemble, reached an average precision of 0.101 (0.090 to 0.115), 3.5 times the base rate; a model using only activity counts reached 2.4 times. These numbers come from the screening pipeline (MacFarlane); we audited them rather than re-running them. The audit reproduced the screened population to within 5 firms (60,998 against 60,993), confirmed that every reported precision, recall and lift is arithmetically consistent with its counts (756 identities, no failures), and found that rebuilding the register from all of its snapshots moves the positives only from 1,745 to 1,764.

Table 5. Firm-level screening results from the cartel-screening study, and what we checked

| Result | Value | Status |
|---|---|---|
| Best model, average precision at the 31 Dec 2022 origin (base rate 2.89%) | 0.101 (0.090 to 0.115), 3.5 times the base rate | Reported by the screening pipeline; arithmetic and population audited |
| Same model, 31 Dec 2023 origin | 0.098, 3.6 times the base rate | Reported |
| Activity counts only | 0.070, 2.4 times | Reported |
| Top decile against deciles 2 to 5, owner links among firms never sanctioned (n = 36,111) | 6.0 to 6.6 times at a cap of 50 companies per name; 2.2 to 3.2 times at a cap of 10 | Reproduced by us from the published scores and the EDR |
| Classic dispersion and timing screens used alone | 0.87 to 1.23 times the base rate | Read from the pipeline's tables; low-dispersion screen 1.04 and 1.00, ten-minute submission screen 0.87 and 0.90 |
| Firm scores applied to pairs | ROC AUC 0.573 | Reproduced by us |
| Median winning bid as a share of the budget, top against bottom score deciles | 0.974 against 0.997; Spearman across deciles 0.33 (p = 0.35) | Reproduced by us |

Notes: Origins and populations as defined in the screening study (three years of bidding before the origin, at least three bids). Average precision intervals are cluster-bootstrap intervals from the pipeline. The owner-link test counts pairs of scored firms that share a founder, beneficial owner or signatory name, per thousand firms, in each score decile, among firms the AMCU never named; it is sensitive to the name cap, as shown.

Three things in Table 5 matter for this paper. First, the ranking corresponds to something outside the enforcement record. Among firms the AMCU never named, the top-scored decile is six times as interlinked by ownership as the middle of the distribution at the looser name cap. At the ten-company cap used in Section 6 the ratio is 2.2 to 3.2, still well above one; a cap that strict also drops genuine owners of many companies. Second, the classic screens built for sealed-bid auctions carry almost no signal here. Within-lot dispersion and the timing of submissions are produced by Prozorro's open auction, in which bidders see the current best price and revise, so they say little about intent. Third, the ranking finds firms that draw sanctions, not firms that win at higher prices. The median winning bid is 96% to 97% of the budget in every score decile except the lowest (99.7%), where about half of the lots have a single bidder, and the ordering across deciles is not significant.

# 8. Robustness

We collect here the checks reported above and several that are only in the appendix.

**Buyer side.** The gap holds across bandwidths from 1% to 10% (21.1 to 22.8 points), in a simple difference of means within 1% (22.7), for the outcome "the cheapest bid lost" (21.6) as well as "was disqualified" (21.5), within firms (16.0), within buyers (21.8), in every year from 2022 to 2025 (20.6 to 23.7), in 2026 tenders published after the original estimate (19.2), and with sealed pre-auction bids as the running variable (14.8). Placebo cutoffs show no jumps, and contests balance on either side of zero. Figure 3 shows these estimates together.

![Figure 3. The outsider penalty across specifications. Difference in the share of close contests in which the buyer disqualified the cheapest bid, outsider minus incumbent, with 95% intervals clustered by buyer. Main estimate: local linear, triangular kernel, 3.1-point bandwidth, tenders published 19 October 2022 to 31 December 2025, unless the label says otherwise. Fixed-effects rows compare contests within 1% of the tie. The placebo rows use either a contest between an experienced and an inexperienced outsider, or a false cutoff on one side of the tie. The dotted line marks the original study's estimate of 20.4 points.](figures/figure3_robustness.png)

**Bidder side.** The ratios are unchanged by stratifying on shared lots. The pair-level comparison does not depend on the AMCU register load: with the earlier load of 29 October 2026 the base rate is 1.21% rather than 1.22%, and the 188 pairs that earlier write-ups called "shared-owner pairs" (a set that pooled owners and signatories under an exact-name match) give 19 pairs named in any decision (10.1%) and 17 in the same decision. Pairs linked only by a bid contact are named in the same decision at 9.5% (29 of 306), and pairs with a register link but no shared contact at 7.1% (13 of 183), so neither source of links carries the result alone (Table 4 and Appendix Table B2).

# 9. Limitations

These limits bound everything above.

1. **Published procurement only.** Ukraine withholds some contracting from publication for national-security reasons during the war, and has hidden some tenders after publication. Defense purchasing in our data is the published part, which may not be where the largest risks sit. Our results are conditional on what was published.
2. **Names, not people.** The company register gives names without identifiers. The ten-company cap trades missed links (owners of many companies, common names that are in fact the same person) for fewer false ones, and the screen's ownership test moves with the cap (Table 5). The pair results are a lower bound on how often recurring rivals are related.
3. **A current register, not a historical one.** We use the company register as it stood in September 2026. Some links may have been created or removed after the bidding we observe, in either direction. Contact links come from the bids themselves and do not have this problem.
4. **Enforcement selects what it can prove.** The AMCU register is the outcome on the bidder side and the source of the screen's labels. It reflects where the regulator looked and what it could prove, its enforcement fell to 199 decisions in 2022 against 662 in 2021, and it records firms and decisions but not tenders.
5. **The register does not say which tender.** We can say that two linked firms were held liable in the same decision. We cannot say the decision concerned the lots on which we saw them meet. Linking decisions to tenders requires the decision texts.
6. **Award history starts in 2015.** A firm's first award from a buyer before February 2015 is invisible, so some firms we call outsiders had history with the buyer. That misclassification would bias the gap toward zero.
7. **A disqualification is not shown to be right or wrong.** The buyer-side gap measures differential treatment, not differential error. The complaint evidence we cite is the original study's and is not reproduced here.
8. **Local comparisons.** The close-contest estimate describes lots where an incumbent and an outsider were nearly tied. It does not describe lots where one firm was far cheaper, or lots with no outsider at all.
9. **Before 2022 the design is weaker.** The pre-invasion estimate is affected by sorting around the tie and is descriptive.

# 10. What the records allow us to infer about corruption

Neither half of the paper measures corruption directly, and we do not estimate how much of Ukrainian procurement is corrupt. What the linked records allow is narrower and, we think, more useful.

On the buyer's side, the records show that a buyer's relationship with a bidder changes how the buyer's compliance check treats the cheapest bid, by about 16 to 22 percentage points depending on the comparison. That is the step where Ukrainian law leaves discretion in a price-only tender, and favoritism, if it exists, has to pass through it. The finding is consistent with favoritism. It is also consistent with honest caution about unknown suppliers, and the records cannot tell those apart for any single tender. What they can do is point to the decisions worth reviewing: a buyer that rejects a narrowly cheapest outsider and awards the lot to its own incumbent has done something the record shows is far more common than chance, and that a reviewer can check against the tender documents.

On the bidders' side, the records show that recurring rivals linked by an owner or a contact are named together in the regulator's bid-rigging decisions at about 27 times the rate of other recurring rivals. Because links like these are also the kind of evidence a regulator can use to prove a case, this is evidence that linked rivals are where enforced collusion is found, not an estimate of how much collusion goes undetected. Nine in ten linked pairs were never named. Some of them are legitimate groups, some may be collusion the regulator has not reached, and the records do not say which. The links were visible years before the decisions, which is the practical point: a reviewer could have started from them.

The inference ends at three places. It ends at prevalence, because published records select what we see and the regulator selects what it pursues. It ends at intent, because a rejection or a shared phone number has innocent explanations in individual cases. And it ends at the specific tender, because the register does not tie decisions to lots. Within those limits, the records answer the question we asked: the competition the bid sheet shows is, in identifiable places, less independent than it looks.

# 11. Conclusion

We asked whether linking Prozorro's bid records to buyers' histories, the company register and the regulator's decisions shows competition that is less independent than the bid sheet suggests. It does, in two places. Buyers disqualify a narrowly cheapest outsider about two and a half times as often as a narrowly cheapest incumbent, and most of that gap remains when the same firm is compared with itself. Recurring rivals that share an owner or a bid contact are named together in bid-rigging decisions at many times the rate of other recurring rivals, years after the links first appeared in the record. Both results come from public data that anyone can link, and both point to decisions and pairs that can be checked one by one. Neither tells us how much corruption there is.

Two inexpensive changes would make the records more useful. Publishing a reason code with every rejection of a best-ranked bid would let anyone measure which grounds drive the outsider gap. Publishing the tender identifiers each AMCU decision concerns would let the bidder-side test move from the firm to the tender.

# Data and code availability

All inputs are public: Prozorro's records (public API), the company register (EDR) and the AMCU register (Ukrainian open-data portal). The warehouse tables, scripts and query identifiers behind every number are listed in Appendix A. The analysis code for this paper is in `analysis/studies/15_linked_records_paper/`.

# Author contributions

To be agreed by all authors (CRediT). Draft for discussion: MacFarlane built the Prozorro warehouse, the cartel-screening pipeline and the original close-contest design and estimate. Crisci rebuilt the AMCU register and the company-register ownership data, audited the screening pipeline, built the independent close-contest replication and the linked-pair analysis, and wrote the manuscript.

# Acknowledgments

[To be completed by the authors.]

# References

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

OECD. (2025). *OECD peer reviews of competition law and policy: Ukraine 2025*. OECD Publishing.

Porter, R. H., & Zona, J. D. (1993). Detection of bid rigging in procurement auctions. *Journal of Political Economy, 101*(3), 518–538. https://doi.org/10.1086/261885

Szucs, F. (2024). Discretion and favoritism in public procurement. *Journal of the European Economic Association, 22*(1), 117–160. https://doi.org/10.1093/jeea/jvad017

Wachs, J., & Kertész, J. (2019). A network approach to cartel detection in public auction markets. *Scientific Reports, 9*, 10818. https://doi.org/10.1038/s41598-019-47198-1

# Appendix A. Definitions, sources and reproduction

**Warehouse tables built for this paper** (versioned, in the project's development schema; nothing shared was modified):

- `MC_PAPER_CONTESTS_V20261201`: one row per lot with the two lowest bids, incumbency, experience and outcomes (built by `outsider_contests.py`, query 01c8c964-0204-4314-001b-805b020ad616).
- `MC_PAPER_PAIR_LINKS_V20261201`: one row per recurring pair with link types and AMCU outcomes (built by `linked_rivals.py`, query 01c8c962-0204-3c63-001b-805b020a7d6e; row and key check 150,994 = 150,994).

**Inputs.** Bid table `MC_BIDV2_BIDS_V20261130C` (built from raw tender documents, 30 November 2026); tender table `GOLD_FEATURE_ENRICHED_TENDERS`; company register `MC_EDR_OWNERS_V20260929`; bid contacts `MC_BID_CONTACTS_V20261106`; pairs `MC_COBID_RINGS_V20261029`; AMCU register `MC_AMCU_DECISIONS_V20261109`.

**Scripts** (all in `analysis/studies/15_linked_records_paper/`): `outsider_contests.py` (Tables 2 and 3, Figures 1 and 3, Appendix Table B1), `outsider_firm_fe.py` (within-firm and within-buyer estimates), `linked_rivals.py` (Table 4, Figure 2, Appendix Table B2), `make_figures.py`. Outputs are in `data/gold/paper/`.

**The name cap.** An earlier version of the ownership test of the screen capped a name at 50 companies within the scored subset. A common Ukrainian name on 400 companies nationally passed that cap whenever fewer than 51 of them were scored, and generated spurious pairs, most of them in the lowest score decile: those pairs came from names attached to a median of 376 companies nationally, against 57 in the top decile. Capping on national frequency removed the anomaly and roughly doubled the top-decile ratio (from about 3 to about 6). We report caps of 10, 20 and 50 because a strict cap also removes genuine owners of many companies.

**Estimation.** Local linear regression is fitted separately on each side of zero with weights 1 − |x|/h. The variance of the difference in intercepts sums, over buyers, the squared difference of each buyer's influence on the two intercepts, with a small-sample factor G/(G − 1). Fixed-effects estimates regress the disqualification indicator on an indicator that the outsider holds the cheapest bid, after removing firm or buyer means, within 1% of the tie, using only firms or buyers observed on both sides.

# Appendix B. Additional tables

Table B1. The outsider penalty by subgroup (cheapest bid disqualified, bandwidth 3.1%, Resolution 1178 period unless stated)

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

Notes: Same estimator as Table 3. Experience counts earlier awards from any buyer by any procedure. In the experience placebo, "incumbent cheapest" is the experienced outsider (10+ earlier awards) and "outsider cheapest" the inexperienced one (at most two). Placebo cutoffs use data from one side of the true cutoff only. Sealed-bid rows use contests where both sealed prices are published (19,443 contests in 2025). Source: `outsider_contests.json`, `outsider_firm_fe.json`.

Table B2. How the link types overlap among the 501 linked pairs

| Shared owner | Shared signatory | Owner of one, signatory of other | Shared parent | Shared bid contact | Pairs | Both named | Same decision |
|---|---|---|---|---|---|---|---|
| | | | | yes | 306 | 32 | 29 |
| yes | | yes | | | 51 | 4 | 4 |
| yes | | | | | 33 | 3 | 3 |
| | yes | yes | | | 32 | 0 | 0 |
| yes | yes | yes | | | 25 | 6 | 4 |
| | yes | | | | 19 | 0 | 0 |
| | | yes | | | 15 | 3 | 2 |
| yes | | yes | | yes | 4 | 1 | 1 |
| Other combinations | | | | | 16 | 2 | 2 |

Notes: Each row is one combination of link types. "Other combinations" groups twelve rarer combinations. Source: `linked_rivals.json` (overlap).
