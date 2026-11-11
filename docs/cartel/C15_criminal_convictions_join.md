# C15. Procurement-related criminal convictions, joined to firms: no concentration in the 188 pairs

`reproduced`, 2026-10-29. `pipeline/bronze/fetch_court_texts.py` ->
`pipeline/silver/parse_court_verdicts.py` -> `pipeline/gold/criminal_firm_flags.py`.
Summary output: `data/gold/criminal_firm_flags.txt`.

C11 showed Ukraine never convicts anyone of bid rigging itself. This asks the follow-up:
do the firms in our pairs show up in convictions for the **related** crimes the people
behind them could be convicted of (embezzlement, fraud, abuse of office, bribery,
official forgery or negligence)?

## Data

| step | count |
|---|---|
| criminal verdicts from 2016 in those offence categories, with a text link | 44,389 |
| texts downloaded and parsed | 43,477 (912 not retrieved) |
| verdicts about public procurement (text rule or Prozorro tender id) | 1,765 |
| of which convicted / acquitted / other | 1,157 / 443 / 165 |
| convictions naming a firm by EDRPOU code / by unique quoted name | 445 / 615 |
| convictions quoting a Prozorro tender id | 130 (292 tenders) |
| distinct firms named in procurement convictions | 2,004 |
| supplier side (bid in Prozorro, or text places them as supplier) | 536 |
| in the 150,994 co-bidding pairs | 366 |

The 25% acquittal rate in procurement cases is real, not a parser error. Sampled
acquittals read "визнати ОСОБА_n невинуватим ... виправдати" in the operative part.
Across all 43,477 verdicts it is 4.6%.

## Result

The pair-level rate is misleading. The 20 best-connected convicted firms account for
58% of flagged pairs, and one firm alone has 1,948 partners. So count firms instead:

| firms in | firms | named in a conviction | rate | by code only | rate |
|---|---|---|---|---|---|
| any co-bidding pair | 38,691 | 366 | 0.95% | 150 | 0.39% |
| the 188 strict pairs | 367 | 4 | 1.09% | 1 | 0.27% |
| AMCU-both pairs | 1,368 | 23 | 1.68% | 9 | 0.66% |

- **Strict pairs: no difference.** 4 of 367 firms, the same as the background rate.
  The 188-pair signal (C1/C2, 8.4x on AMCU) does not appear in criminal convictions.
- **AMCU-sanctioned pairs: a weak overlap**, about 1.7x at firm level. Among supplier-side
  convicted firms, 37 of 536 (6.9%) also have an AMCU ruling, against 3.8% of bidders.

## Reading

`contradicted`: the idea that convictions for related crimes would supply a criminal
label for our pairs. They barely touch them. This fits C11: the criminal route in
procurement mostly prosecutes officials on the **buyer** side (1,468 of 2,004 named firms
are buyer-side only), for embezzlement and negligence. It does not prosecute supplier
collusion.

Limits: the link is always to a company, never to a person. Individuals are redacted to
ОСОБА_n in the published texts, and no attempt was made to identify them. "Named in a
conviction" can mean the firm was the vehicle, the counterparty, or only mentioned. The
name match uses nationally unique quoted names only, and the code-only column is the
conservative version.

---

© 2026 Mark Crisci. All rights reserved. Proprietary and confidential: no part of this work, including its methods, may be copied, distributed, presented or used without written permission.
