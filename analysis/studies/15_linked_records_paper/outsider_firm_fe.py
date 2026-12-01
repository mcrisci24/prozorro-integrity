# © 2026 Mark Crisci. All rights reserved. Proprietary and confidential; see LICENSE.
"""Within-firm and within-buyer versions of the close-contest comparison (paper v1, section 5.4).

Reads the contest table built by outsider_contests.py. For contests in the Resolution 1178 period within one
percent of the cutoff, regresses "the cheapest bid was disqualified" on "the cheapest bid came from the outsider"
with (a) no fixed effects, (b) fixed effects for the cheapest firm, (c) fixed effects for the buyer. In (b) the
comparison is the same firm, sometimes the buyer's incumbent and sometimes an outsider elsewhere. Standard errors
are clustered by buyer. Only hashed ids and two numbers per contest leave the warehouse.
Writes data/gold/paper/outsider_firm_fe.json.
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from lib.paths import GOLD  # noqa: E402

TABLE = "PROZORRO.DEV.MC_PAPER_CONTESTS_V20261201"
H = 0.01

PULL = f"""
SELECT ABS(HASH(buyer)) % 100000000 AS buyer_h, ABS(HASH(f1)) % 1000000000 AS firm_h,
       IFF(inc2 = 1, 1, 0) AS outsider_cheapest, COALESCE(d1, 0) AS disq
FROM {TABLE}
WHERE period = 'res1178' AND one_bid_per_firm AND two_firms AND no_tie AND decided AND inc1 + inc2 = 1 AND gap < {H}"""


def within(d, fe):
    y, x, g = d["disq"].astype(float), d["outsider_cheapest"].astype(float), d["buyer_h"]
    if fe:
        keep = d.groupby(fe)["outsider_cheapest"].transform("nunique") > 1     # only units seen on both sides
        d = d[keep]
        y = d["disq"] - d.groupby(fe)["disq"].transform("mean")
        x = d["outsider_cheapest"] - d.groupby(fe)["outsider_cheapest"].transform("mean")
        g = d["buyer_h"]
    else:
        y, x = y - y.mean(), x - x.mean()
    b = float((x * y).sum() / (x * x).sum())
    e = y - b * x
    s = (x * e).groupby(g.to_numpy()).sum()
    G = len(s)
    se = float(np.sqrt(G / (G - 1) * (s ** 2).sum()) / (x * x).sum())
    return {"estimate": b, "se": se, "ci_lo": b - 1.96 * se, "ci_hi": b + 1.96 * se, "n": int(len(d)), "clusters": int(G),
            "units": int(d[fe].nunique()) if fe else None}


def main():
    import snowflake.connector
    con = snowflake.connector.connect(connection_name="prozorro")
    cur = con.cursor()
    cur.execute("ALTER SESSION SET STATEMENT_TIMEOUT_IN_SECONDS = 1800")
    t = time.time()
    cur.execute(PULL)
    d = cur.fetch_pandas_all()
    d.columns = [c.lower() for c in d.columns]
    qid, secs = cur.sfqid, round(time.time() - t, 1)
    con.close()
    res = {"window": H, "qid": qid, "seconds": secs, "rows": len(d),
           "no_fe": within(d, None), "firm_fe": within(d, "firm_h"), "buyer_fe": within(d, "buyer_h")}
    (GOLD / "paper" / "outsider_firm_fe.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
    for k in ("no_fe", "firm_fe", "buyer_fe"):
        r = res[k]
        print(f"{k:9s} {100*r['estimate']:+.1f} pp [{100*r['ci_lo']:.1f}, {100*r['ci_hi']:.1f}] n={r['n']:,} units={r['units']}")


if __name__ == "__main__":
    main()
