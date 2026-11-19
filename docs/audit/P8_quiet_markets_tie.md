# P8. Quiet markets: one figure changes from run to run (a tie at LIMIT 6000)

**Found:** 19 November 2026, when the platform's regression test against the console baseline
failed (`test_quiet_markets_default`: 2% now, 3% in the 17 Nov baseline).
**Status:** `reproduced`; not fixed.

## What happens

The Quiet markets section (console `analysis/dashboard/app.py`, around line 869; platform
`platform/apps/api/app/services/quiet.py`) loads the top 6,000 pairs:

    ... WHERE c.n_shared >= {mn} ORDER BY c.n_shared DESC LIMIT 6000

At the default of 5+ shared lots there are 76,985 pairs. The 6,000th has 32 shared lots, and **275
pairs tie at 32, of which only 37 are kept**. Which 37 is up to the warehouse on each run (query
`01c88538-0104-21bc-001b-805b01f8614e`). The same holds at 3+ shared lots.

## What it changes

- "Other pairs in the zone where both firms were sanctioned" is computed over those 6,000 rows,
  so it moves between runs: 3% when the baseline was captured, 2.4% today.
- The pairs with ties (shared owner or contact) are queried separately and are not affected.
- The console and the platform both carry it. They agreed on 17 Nov only because the platform's
  cached result came from the same moment.

## Fix (not applied)

Add a tie-break, `ORDER BY c.n_shared DESC, c.firm_a, c.firm_b`, in both. The figure then becomes
fixed, but it may differ from the 3% shown before. The baseline then needs to be captured again.
