# C18. Officers, named convictions, and the live refresh

`reproduced`, 2026-11-07, after the CLAUDE.md change to rule 8 (personal data allowed; name
procurement officers where possible). Rule 1 still applies: a named officer or person is a
pattern to review, not a finding of wrongdoing.

## A. Officer-level favouritism (the professor's original question)

`analysis/pipeline/warehouse/build_tender_officers.py` -> `PROZORRO.DEV.MC_TENDER_OFFICERS_V20261107`
(query `01c84102`, 1,485s): the contact person on each of 2,430,896 tenders. On 1,194,916
(50.1%) it is a named person; 37,564 officers. `analysis/studies/7_buyers_officers_contacts/officer_favouritism.py`
-> `data/gold/officer_favouritism.txt`, `officer_supplier_favouritism.csv`,
`officer_favoured.csv` (names, buyers), `officer_follow_cases.csv`.

- Same test as C16 B with the officer in place of the buyer. 13,840 relationships with 10+
  bids to judge; **161 favoured (1.2%) at 137 officers; 70 (43%) not flagged at buyer level**,
  hidden inside large buyers with several officers.
- **DASU:** tenders an officer gave the favoured supplier, when audited with codes, carry
  `corruptionAwarded` in 54.5% vs 41.7% for the same officers' other tenders (66/121 vs
  310/744, p = 0.01); audited 6.42% vs 5.44% (p = 0.04).
- AMCU-sanctioned firms are under-represented (0.5% vs 1.2%, p = 0.02), as at buyer level:
  favouritism is buyer-side behaviour, not bid rigging between firms.
- Largest by wins above expectation: education departments of Kyiv's Dniprovskyi and
  Darnytskyi districts (two officers, 107 extra wins each), a Pension Fund regional office,
  National Guard unit 3078, and others in `officer_favoured.csv`.

## B. Does the supplier follow the officer?

Officers seen at buyer A then buyer B (5+ tenders at each). Suppliers that won 3+ lots on
the officer's tenders at A vs the old buyer's other 3+-lot suppliers: did each start winning
at B within 2 years of the officer's arrival, having not won there in the 2 years before?

| identity | officers | the officer's suppliers | other suppliers | p |
|---|---|---|---|---|
| same name and same phone | 176 | **17.7%** (123/696) | 12.5% (615/4,904) | 3e-4 |
| same name only | 414 | 6.9% (153/2,225) | 10.6% (2,277/21,429) | 8e-9 |

The phone-confirmed group is the same person; name-only movers mix in namesakes (different
people at different buyers), which is why the sign flips. **Suppliers follow an officer who
moves, 1.4 times as often.** 276 cases listed for review.

## C. Naming the convicted, lawfully

`analysis/studies/5_courts_and_nazk/court_names.py` -> `data/gold/court_named_convictions.csv`. NAZK's
register publishes convicted people's names with the court case number (61,395 records with
a case number, 58,059 people). Joined on case number: 12,723 of 43,477 verdicts named
(29.3%); **288 of the 1,157 procurement convictions (24.9%)**. Of the 393 people named in
procurement verdicts, 12 share a full name with a Prozorro contact officer and 238 with a
company founder or director (65 of a company that bid). Name matches need checking.
Victims, witnesses, acquitted and unconvicted people are not identified: no public source
names them, and inferring them is what the redaction law prevents.

## D. The live refresh

`BRONZE_RAW_TENDERS` stopped loading on 23 April 2026 (Matt's loader; our role cannot write
to it). Snowflake cannot call the internet from `PROZORRO_READ_DEV_ROLE`, so
`analysis/pipeline/warehouse/refresh_live.py` runs on this machine: pages the public feed
into `PROZORRO.DEV.MC_FEED_TENDERS`, refreshes `MC_LOT_BIDS_LIVE`, `MC_BID_CONTACTS_LIVE`,
`MC_TENDER_OFFICERS_LIVE` (and view `MC_V_LOT_BIDS_LIVE_UNMASKED`) for changed tenders, and
reloads owners monthly into `MC_V_EDR_OWNERS_LATEST`. Tested 2026-11-07: 439 tenders loaded
and refreshed, status ok. Scheduling it (Windows Task Scheduler, 03:00 daily) needs Mark to
run the registration command; Claude was not permitted to create a persistent task.

---

© 2026 Mark Crisci. All rights reserved. Proprietary and confidential: no part of this work, including its methods, may be copied, distributed, presented or used without written permission.
