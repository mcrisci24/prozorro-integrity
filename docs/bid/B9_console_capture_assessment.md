# B9. Can the signed-in console capture a supplier's own price before the deadline?

2026-12-01. Assessment only: nothing was built, and the console stays relative-only. Predictions captured this way are not
evidence under B1 v3.2. They need their own protocol revision, written and committed before any capture is used.

## Why the question arises

The feed cannot produce pre-deadline predictions:
- `refresh_live.py` keeps only tenders in `complete`, `active.awarded`, `active.qualification`, `unsuccessful` and
  `cancelled` (`KEEP_STATUS`). Open tenders (`active.tendering`) are never fetched. `inspected`
- In the stored feed (471,581 in-scope versions; qid 01c8c921-0204-461f-001b-805b020b01c6), 382 versions were fetched
  before their deadline. None had bids. Prices first appear after the deadline. `reproduced`
- Public API check of open tenders: see "Point-in-time check" below.
- The B1 v3 point-in-time features stop at the deadline.

So group 1 (scored before the deadline) is empty by construction for feed-based scoring.

## What the console does today (`inspected`)

| Item | Now | Needed for a pre-deadline prediction |
|---|---|---|
| Inputs | Firm EDRPOU (typed, unverified), buyer, CPV, procedure, budget, deadline date (time assumed 18:00), cost | Tender and lot ID; deadline and budget read from the Prozorro API at capture; the supplier's own proposed price |
| Output | Relative positions over a price grid (`relative_only`, from `current.json` = v2 run `bid_20261130_105559`) | Unchanged on screen. The probability for the proposed price is computed with the frozen `bid_v3_20261201_112946_v31` bundle and stored, never shown |
| Record kept | One `usage_events` row (kind `bid_price`, path only); 3 so far | An append-only capture row (below) |
| History cutoff | `history.params(asof=now)` reads `MC_BIDV2_BIDS_V20261130C`, a fixed table built 2026-11-30, so history ages (warning after 14 days) | A history source refreshed with the feed |
| History clock | `asof` is the machine's local time (US Eastern), compared with Kyiv wall-clock availability dates. That is conservative: the last ~7 h of history are dropped, nothing leaks | Kyiv time, stated in the record |
| Identity | Orgs have no verified EDRPOU | A verified link between the org and the firm (for example a qualified e-signature, or matching later against the bid actually submitted) |
| Users | 12 accounts: 10 on example.test, 1 on integrity.localhost, 1 personal address; no supplier customers | Real suppliers who bid |

## What a capture would need

1. **Capture endpoint** (`POST /api/v1/bid/capture`, signed in):
   - Takes the tender and lot ID and the proposed price.
   - Refuses after the deadline, which is read from the Prozorro API at that moment and never typed.
   - Scores with the frozen bundle using history cut at the capture time.
   - Stores one row: org, user, firm EDRPOU, tender, lot, stage, proposed price, budget, deadline (UTC), server time
     of capture (UTC), history cutoff, data-through date, bundle run and hashes, the feature vector, the probability,
     and the hash of the previous row.
   - No update or delete route. Hashes are exported daily to the warehouse, so Snowflake's own clock is a second
     witness to the capture time.
2. **Display unchanged:** the screen still shows relative positions only.
3. **Matching after disclosure:** the job finds the firm's bid on that lot.
   - It counts toward evaluation only if the submitted price equals the captured price (to the hryvnia).
   - Every other outcome is reported and not counted: a different price, no bid, a different firm, or a withdrawn
     bid.
4. **Timing check:** all three inputs exist at capture, so these predictions can satisfy the pre_deadline definition
   of B1 v3.2.
   - Inputs: the supplier's typed price, the tender attributes from the API at capture, and history before the capture
     time.
   - Check: capture time < deadline, price recorded at capture time, history cutoff <= capture time.

## Why it cannot carry the release decision in this window

- **Volume.** Section 6 needs at least 20,000 resolved bids in 6,000 lots per stage by 2027-04-01. There are no
  supplier users, so captures cannot reach that. They would be a separate, longer-running evidence stream.
- **Selection.** Users choose which tenders to price, and what the console shows may change the price they submit.
  An evaluation would describe the model as used by those users, not all bids.
- **Identity.** Until an org is verified as the firm, anyone can capture for any EDRPOU, and outcome matching is the
  only check.

## Risks to settle first

- **Confidentiality.** A sealed price held before the deadline is exactly what a cartel would want. It needs:
  - org-only access;
  - encryption at rest;
  - no aggregates or alerts that reveal captured prices before the deadline;
  - deletion after matching;
  - legal advice on holding sealed bid prices.
- **Credentials.** The project's warehouse credentials were exposed over chat (CLAUDE.md rule 4). Storing sealed
  prices raises the cost of that exposure. Rotate the credentials before any capture goes live.
- **Production hosting.** The API currently runs as a local dev server, which the desktop app stopped today. Captures
  need an always-on service with backups.

## An option that needs no suppliers (also a protocol change)

1. **Before the deadline:** for each open lot, save the tender inputs, buyer and market history as of that time, a
   daily snapshot of firm history, and the bundle hash.
2. **After disclosure:** evaluate the saved function at each bid's actual price.

Every input except the price is fixed before the deadline. The price is not, so this does not meet the pre_deadline
definition and would be a separate group. It also requires fetching open tenders (a `KEEP_STATUS` change to the
nightly ingestion), which needs Mark's approval.

## Recommendation

- Keep feed-based group 2 as the release evidence for this window (B1 v3.2).
- If a pre-bid claim matters commercially, write B1 v4 for console captures first, including all of:
  - the matching rule;
  - the selection caveat;
  - separate reporting;
  - no pooling with feed evidence.
- Then build the capture endpoint with the safeguards above, after the credentials are rotated.

## Point-in-time check of open tenders (public API)

Run on 2026-12-01 (`reproduced`):
- Listed the 1,000 most recently modified tenders from `public-api.prozorro.gov.ua/api/2.5/tenders`. 196 were open
  (`active.tendering`) in an in-scope procedure.
- Fetched the first 40 of them: 22 open tenders (aboveThreshold) and 18 price quotations.
- None had a `bids` field and none exposed a price. Prozorro withholds bids until the tender period ends, so no source
  available to us has a supplier's price before the deadline except the supplier.

Script: scratchpad `open_tender_probe.py`; no credentials, anonymous public API.
