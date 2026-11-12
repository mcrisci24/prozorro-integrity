# C14. Bid submission timing: a real pattern that does not predict enforcement

`reproduced`, `analysis/amcu/bid_timing.py` (query `01c7e79d`, 1,768s, 531,536 pairs)
and `analysis/studies/6_models/size_matched_test.py`, 2026-10-22.

Timing was the best remaining idea. Every behavioural feature tried so far turned out
to be a size proxy or to point the wrong way (C12). Two firms filing their bids minutes
apart, repeatedly, is joint preparation, and it does not scale with firm size.

GOLD defines `SIGNAL_SHORTEST_INITIAL_BID_GAP` for exactly this and leaves it NULL in
all 28,753,062 rows (C13), so it was rebuilt from BRONZE: `bids[].date` is present on
96.9% of bids and `tenderPeriod.endDate` on 100%.

## Result 1: it does not separate sanctioned firms from size-matched controls

Added to the size-matched design, which holds firm size constant:

| feature | sanctioned | matched control | SMD | expected sign |
|---|---|---|---|---|
| filed within an hour | 0.390 | 0.364 | **+0.11** | + |
| filed within ten minutes | 0.252 | 0.251 | **+0.00** | + |
| filed within one minute | 0.010 | 0.010 | **-0.02** | + |
| median gap, logged | 9.533 | 9.623 | **-0.05** | - |

Behaviour-only AUC inside the matched sample moved from **0.678 to 0.680**. Adding five
timing features changed nothing.

`contradicted` as a predictor of AMCU adjudication. Only the one-hour window clears the
0.1 threshold, and at that width it is close to meaningless.

## Result 2: a correction to a number I quoted

The first pass reported **6,723 pairs that file within ten minutes of each other on
every shared lot**, described as hard to do by accident. That was inflated.

**69.3% of those pairs share only three lots**, against 28.2% of pairs overall. With
three observations, "always within ten minutes" is cheap. Conditioning on how much
evidence there actually is:

| shares at least | pairs | always within 10 min | rate | expected by chance |
|---|---|---|---|---|
| 3 lots | 531,536 | 6,723 | 1.26% | 2,436 |
| 5 lots | 297,449 | 800 | 0.27% | 38 |
| **10 lots** | 140,459 | **38** | 0.03% | ~0 |
| 20 lots | 66,199 | 3 | 0.00% | ~0 |
| 50 lots | 24,018 | **0** | 0.00% | ~0 |

The chance column assumes each lot is an independent draw at the overall 16.6% rate.
Observed exceeds it at every level, so the clustering is real. But the honest headline
is **38 pairs**, not 6,723, and at 50+ shared lots there are none at all.

## Result 3: the 38 are weakly enriched, one way only

| among pairs sharing 10+ lots | base rate | the 38 | p |
|---|---|---|---|
| **either** firm AMCU-sanctioned | 13.35% | **26.3%** | **0.029** |
| **both** firms sanctioned | 1.00% | **0.0%** | 1.000 |

Either-sanctioned is about double the base rate and marginally significant. **Both
sanctioned is zero**, which is the measure that matters for collusion: AMCU sanctions
firms for concerted action *with each other*, so a genuine cartel pair should appear
twice. None of these 38 do.

Compare the ownership result, where both-sanctioned was the enriched quantity at 10.11%
against 1.21%, an 8.4x lift at p=3.0e-12. Shared ownership finds pairs AMCU has
adjudicated together. Synchronised timing does not.

## What to conclude

1. **Timing is dropped as a model feature.** It adds 0.002 AUC and its strongest
   version points the right way only at the one-hour window.
2. **The 38 pairs are a screen output worth a manual look**, not evidence. 10 to 30
   shared lots each, filing within ten minutes every single time, which is improbable
   under any independent-behaviour model. Whether that is collusion, a shared bid
   preparation agent, or the same office filing for two clients cannot be settled from
   timestamps.
3. **One honest alternative explanation** is not excluded. Submission times cluster
   near deadlines: Spearman between the within-ten-minutes share and absolute lead time
   is +0.214. Some synchrony is two firms both filing at the last minute, independently.
4. **A data-quality caveat.** Median lead time is negative for much of the file,
   meaning bids timestamped after `tenderPeriod.endDate`. That is period extensions or
   last-modified semantics, not time travel, and it means lead time should not be used
   as a feature without further work.

## The broader pattern now visible

Four independent attempts to find a behavioural signal that predicts AMCU adjudication
have now failed in the same way:

| attempt | outcome |
|---|---|
| 27-feature model | size alone reaches 0.758 of the full model's 0.752 |
| seven learners incl. neural nets | all within 0.01 of logistic |
| size-matched behaviour | survives, but five of seven signals point the wrong way |
| **bid timing** | **+0.002 AUC** |

This is consistent and it is informative rather than disappointing: **AMCU adjudication
is largely not predictable from bidding behaviour**, because it is driven by who gets
investigated. The descriptive findings are unaffected, because they measure association
with an adjudicated outcome rather than trying to forecast it.

```
py -3.12 analysis/run.py bid_timing          # [SF], 1,768s, rebuilds the pair file
py -3.12 analysis/studies/6_models/size_matched_test.py # local, includes the timing features
```

---

© 2026 Mark Crisci. All rights reserved. Proprietary and confidential: no part of this work, including its methods, may be copied, distributed, presented or used without written permission.
