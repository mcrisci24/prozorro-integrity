# Peter's report as shown on screen (transcribed from Mark's screenshots, 2026-11-17). `reported`, not verified.

Title: "Detecting Buyer Favoritism in Public Procurement". Empirical Audit of 27.75 Million Awards & 208k Buyer-Years in Ukraine (2018-2025). Study A: Buyer Steering.

## Header numbers

- 27.75M awards audited.
- 208,287 buyer-years.
- 39.5% of buyers have HHI above 2,500 (the US DOJ line).
- Split-half reliability: rho = 0.48.

## 1. Concentration

- Median buyer HHI: 2,067.
- 39.5% of buyers exceed 2,500.
- Median top-1 supplier share: 35.0%.
- More than 25% of buyers give more than 50% to one firm.
- The chart is titled "All channels, 211,129 buyer-years".
- Chart footnote:
  - buyer-years with at least 5 awards, 2017-2025;
  - value = real spend (Dec-2021 UAH);
  - excludes 'other' and defence buyers, the masked supplier 88888888, and implausible spend;
  - "Preliminary and descriptive: no comparison with what the market would predict yet."

## 2. Why not just flag HHI above 2,500

- Natural monopolies.
- Small purchasing volume.

## 3. Method

- H0: the buyer's vendor dispersion matches the regional peer average.
- HA: the buyer channels money to a favoured vendor beyond normal peer supply.
- Step 1: regional peer baseline (neighbouring buyers in the same sector).
- Step 2: volume adjustment.
- Step 3: the excess favouritism gap.
- Reliability: odd vs even months, rho = 0.48 (p < 0.001), described as "proves bias is a persistent institutional habit".
- Favoured vendors: captured at least 5x the peer market share (FDR q < 0.05).

## 4. Mechanisms

Favoured vendors (at least 5x historical market share) are compared with ordinary winners across 664k competitive auctions, 17.8M awards and EDR links.

| channel | definition | favoured | ordinary | difference | verdict |
|---|---|---|---|---|---|
| A2 Disqualifying cheaper rivals | disqualifying lower-priced bids in open auctions | 10.35% | 12.24% | -1.89 pp (0.85x), 95% CI [-2.05, -1.73] | REJECTED |
| A5 Direct award backdoor | bypassing tenders for contracts above 200k UAH | 38.73% | 26.16% | +12.57 pp (1.48x) | CONFIRMED, "primary off-market backdoor" |
| A3 Staged puppet bidders | losing rival in an auction shares a common EDR owner | 0.1099% | 0.0635% | 1.73x, 95% CI [1.03, 2.91] | CONFIRMED |

Key finding as stated: "Buyers do not referee-rig auctions by disqualifying cheaper rivals in plain sight (A2 rejected). Instead, corruption relies on two stealth doors: bypassing tenders with direct awards (A5: 1.48x) and bringing affiliated puppet companies to stage competition (A3: 1.73x)."

## 5. Audit targets

| buyer group | as stated |
|---|---|
| Local authorities | 3.4x higher favouritism than central ministries (excess HHI +1,228), Priority 1 |
| General public bodies | 3.2x (excess HHI +1,181), Priority 2 |
| Central ministries | cleanest baseline (excess HHI +365), "high media scrutiny" |

### Case A: Mykolaiv City Council Education Dept

- Name and code as given: Управління освіти Миколаївської міськради, ЄДРПОУ **02142359**.
- Total spend 392.3M UAH; direct awards 82.0%.
- Excess concentration gap: +4,738 above regional peers.
- "A single vendor (EDRPOU **42459279**) captured 177.4M UAH (45.2% share); top 2 vendors absorbed nearly 70% of total budget."

### Case B: Oliivka Village Council of Zhytomyr Raion

- ЄДРПОУ 04348409.
- Procedure: 100% formal open tenders.
- Puppet rival rate 5.77%, against a 0.06% normal baseline: about 100x.
- "in 5.77% of competitive duels, the losing rival shared corporate directors or registered addresses in EDR with the winner".

Footer: Presented for Academic Review, New College of Florida, November 2026.
