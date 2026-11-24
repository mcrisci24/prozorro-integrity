# © 2026 Mark Crisci. All rights reserved. Proprietary and confidential; see LICENSE.
"""Do the state's own risk indicators find violations? Each official indicator scored against outcomes.

Prozorro computes automatic risk indicators for the State Audit Service (DASU). They were chosen by
expert consultation, not by how often they lead to findings. DASU's monitoring records keep the
indicator IDs that fired on each monitored tender (RAW_DATA:riskIndicators), which lets us ask, per
indicator:

  1. FINDINGS. When DASU monitored a tender this indicator flagged, how often did it find a
     violation, against monitorings with no indicator recorded in the SAME YEARS (each indicator's
     baseline is weighted by its own mix of years, because DASU's finding rate moves year to year).
     For 2020-2024, the years DASU recorded violation codes: which violations.
  2. SANCTIONS. For monitorings opened 2019-2023 (so a full two years of AMCU decisions follow):
     was the tender's winner sanctioned by AMCU for bid rigging within 730 days.
  3. Our own "cheapest bid lost" rule (C21/C22) on the same footing, for comparison.

Names come from Prozorro's public code (github.com/ProzorroUKR/prozorro-risks, commit 03c9920,
5 Oct 2026). The pre-2022 RISK1/RISK2 codes are not in it and are shown by code only.

Limits: only monitored tenders carry indicator IDs, so this measures precision when audited, not how
often an indicator fires across all tenders. Monitorings with no indicator recorded are the baseline,
which mixes fiscal, complaint and media triggers. Aggregates only; nothing is written to the warehouse.

    py -3.12 analysis/run.py official_indicators
"""
from __future__ import annotations

import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parents[2]))
from lib.paths import GOLD  # noqa: E402

import json  # noqa: E402
import time  # noqa: E402

import pandas as pd  # noqa: E402
import snowflake.connector  # noqa: E402
from scipy.stats import binomtest  # noqa: E402

OUT_JSON = GOLD / "official_indicators.json"
OUT_CSV = GOLD / "official_indicators.csv"
MON = "PROZORRO.BRONZE.INCOMPLETE_RAW_DOZORRO_MONITORINGS"
LB = "PROZORRO.DEV.MC_V_LOT_BIDS_LIVE_UNMASKED"
AMCU = "PROZORRO.DEV.MC_V_AMCU_DECISIONS_LATEST"
MIN_N = 30                                  # indicators audited fewer times are listed, not scored

# English names; Ukrainian originals in ProzorroUKR/prozorro-risks src/prozorro/risks/rules/
NAMES = {
    "sas24-3-1": "Buyer did not carry out the complaints body's decision on time",
    "sas24-3-2": "Buyer rejected at least two bids other than the winner's (goods, services)",
    "sas24-3-2-1": "Buyer rejected at least two bids other than the winner's (works)",
    "sas24-3-4": "Contract price raised and term changed (more than once in 90 days)",
    "sas24-3-5": "Buyer rejected at least two bidders without the 24-hour chance to fix errors",
    "sas24-3-7": "Works contract completed under 60 days after signing",
    "sas24-3-9": "Buyer re-awards a bidder after the complaints body ruled against it",
    "sas24-3-10": "Winner not rejected although it failed to publish required documents",
    "sas24-3-11-1": "Contract signed outside the e-system after an open tender",
    "sas24-3-11-2": "Contract signed outside the e-system while a complaint was pending",
    "sas24-3-13": "Unjustified use of the 24-hour fix in a simplified purchase",
    "sas24-3-14-1": "No open tender for goods or services worth 400k UAH+ a year (splitting)",
    "sas24-3-14-2": "No open tender for works worth 1.5M UAH+ a year (splitting)",
    "sas24-3-15": "Buyer rejected at least two bidders while a complaint was pending",
    "sas-3-1": "Buyer did not carry out the complaints body's decision",
    "sas-3-2": "Buyer rejected every bid except the winner's (goods, services)",
    "sas-3-2-1": "Buyer rejected every bid except the winner's (works)",
    "sas-3-3": "Buyer buys from one supplier under 4+ item codes (goods, services)",
    "sas-3-3-1": "Buyer buys from one supplier under 4+ item codes (works)",
    "sas-3-4": "Unit price changed more than once in 90 days",
    "sas-3-5": "Buyer rejected at least two bidders",
    "sas-3-6": "Expected value inflated (award 30%+ below it)",
    "sas-3-7": "Works contract completed under 60 days after signing",
    "sas-3-8": "24-hour fix used after a complaints-body ruling on the supplier",
    "sas-3-9": "Buyer re-awards a bidder after the complaints body ruled on it",
    "ari-1-1": "Three or more contract amendments",
    "ari-1-2": "Two or more amendments for 'quality improvement'",
}

UR = "ARRAY_CONTAINS('rejectionOfBidsNotByLaw'::VARIANT, COALESCE(RAW_DATA:conclusion:violationType, ARRAY_CONSTRUCT()))"
SR = "ARRAY_CONTAINS('corruptionAwarded'::VARIANT, COALESCE(RAW_DATA:conclusion:violationType, ARRAY_CONSTRUCT()))"
BASE = f"""m AS (
  SELECT RAW_DATA:tender_id::STRING AS tid, RAW_DATA:dateCreated::TIMESTAMP_TZ::DATE AS d,
         YEAR(RAW_DATA:dateCreated::TIMESTAMP_TZ) AS y,
         COALESCE(RAW_DATA:riskIndicators, ARRAY_CONSTRUCT()) AS ri,
         IFF(RAW_DATA:conclusion IS NOT NULL, 1, 0) AS concluded,
         IFF(RAW_DATA:conclusion:violationOccurred::BOOLEAN, 1, 0) AS viol,
         IFF(ARRAY_SIZE(RAW_DATA:conclusion:violationType) > 0 AND YEAR(RAW_DATA:dateCreated::TIMESTAMP_TZ) BETWEEN 2020 AND 2024, 1, 0) AS coded,
         IFF({UR}, 1, 0) AS ur, IFF({SR}, 1, 0) AS sr,
         IFF(RAW_DATA:eliminationResolution:result::STRING = 'completely', 1, 0) AS fixed
  FROM {MON} WHERE RAW_DATA:dateCreated IS NOT NULL)"""
AGG = """COUNT(*) AS n, SUM(concluded) AS conc, SUM(viol) AS viol, SUM(coded) AS coded, SUM(ur) AS ur,
         SUM(sr) AS sr, SUM(IFF(viol = 1, fixed, 0)) AS fixed"""
W = f"""w AS (SELECT tid, ANY_VALUE(winner) AS winner FROM {LB} WHERE winner IS NOT NULL GROUP BY 1),
  a AS (SELECT TRIM(code) AS edrpou, TRY_TO_DATE(decision_date) AS dd FROM {AMCU} WHERE TRY_TO_DATE(decision_date) IS NOT NULL),
  ma AS (SELECT m.*, (w.tid IS NOT NULL) AS in_lb,
                EXISTS (SELECT 1 FROM a WHERE a.edrpou = w.winner AND a.dd > m.d AND a.dd <= DATEADD(day, 730, m.d)) AS amcu2y
         FROM m LEFT JOIN w ON w.tid = m.tid WHERE m.y BETWEEN 2019 AND 2023)"""

Q = {
    "by_indicator_year": f"""WITH {BASE}
      SELECT f.value::STRING AS ind, y, {AGG} FROM m, LATERAL FLATTEN(input => m.ri) f GROUP BY 1, 2""",
    "baseline_year": f"""WITH {BASE}
      SELECT y, {AGG} FROM m WHERE ARRAY_SIZE(ri) = 0 GROUP BY 1""",
    "any_indicator_year": f"""WITH {BASE}
      SELECT y, {AGG} FROM m WHERE ARRAY_SIZE(ri) > 0 GROUP BY 1""",
    "amcu_by_indicator": f"""WITH {BASE}, {W}
      SELECT f.value::STRING AS ind, y, COUNT_IF(in_lb) AS n_lb, COUNT_IF(in_lb AND amcu2y) AS amcu
      FROM ma, LATERAL FLATTEN(input => ma.ri) f GROUP BY 1, 2""",
    "amcu_baseline": f"""WITH {BASE}, {W}
      SELECT y, COUNT_IF(in_lb) AS n_lb, COUNT_IF(in_lb AND amcu2y) AS amcu FROM ma WHERE ARRAY_SIZE(ri) = 0 GROUP BY 1""",
    "cheapest_lost_year": f"""WITH {BASE},
      l AS (SELECT tid, lot_id, ANY_VALUE(n_bidders) AS nb, MAX(IFF(edrpou = winner, amount, NULL)) AS w,
                   MIN(amount) AS mn, COUNT(amount) AS na
            FROM {LB} WHERE n_bidders >= 2 AND winner IS NOT NULL GROUP BY 1, 2 HAVING na = nb AND w IS NOT NULL),
      t AS (SELECT tid, MAX(IFF(w > mn, 1, 0)) AS lost FROM l GROUP BY 1)
      SELECT y, {AGG} FROM m JOIN t ON t.tid = m.tid WHERE t.lost = 1 GROUP BY 1""",
}


def run() -> dict:
    c = snowflake.connector.connect(connection_name="prozorro", application="mark_official_indicators",
                                    session_parameters={"QUERY_TAG": "official indicators (read-only)",
                                                        "STATEMENT_TIMEOUT_IN_SECONDS": 1200})
    cur, res, log = c.cursor(), {}, []
    for k, sql in Q.items():
        t0 = time.time()
        cur.execute(sql)
        cols = [d[0].lower() for d in cur.description]
        res[k] = pd.DataFrame(cur.fetchall(), columns=cols)
        for col in res[k].columns:
            if col != "ind":
                res[k][col] = pd.to_numeric(res[k][col])
        log.append({"query": k, "qid": cur.sfqid, "sec": round(time.time() - t0, 1), "rows": len(res[k])})
        print(log[-1], flush=True)
    c.close()
    return {"res": res, "log": log}


def family(ind: str) -> str:
    return "2024 set (sas24)" if ind.startswith("sas24") else ("2022-23 set (sas)" if ind.startswith("sas-")
                                                               else ("contract (ari)" if ind.startswith("ari") else "pre-2022 (RISK)"))


def score(r: dict) -> pd.DataFrame:
    iy, base = r["by_indicator_year"], r["baseline_year"].set_index("y")
    base["vrate"] = base.viol / base.conc
    base["urrate"] = base.ur / base.coded.where(base.coded > 0)
    ay, ab = r["amcu_by_indicator"], r["amcu_baseline"].set_index("y")
    ab["rate"] = ab.amcu / ab.n_lb
    rows = []
    for ind, g in iy.groupby("ind"):
        conc, viol = int(g.conc.sum()), int(g.viol.sum())
        exp_v = float((g.conc * g.y.map(base.vrate)).sum() / conc) if conc else float("nan")
        coded, ur, sr = int(g.coded.sum()), int(g.ur.sum()), int(g.sr.sum())
        a = ay[ay.ind == ind]
        n_lb, amcu = int(a.n_lb.sum()), int(a.amcu.sum())
        exp_a = float((a.n_lb * a.y.map(ab.rate)).sum() / n_lb) if n_lb else float("nan")
        p = binomtest(viol, conc, exp_v).pvalue if conc >= MIN_N and 0 < exp_v < 1 else float("nan")
        rows.append({
            "indicator": ind, "family": family(ind), "name": NAMES.get(ind, "(name not in Prozorro's public code)"),
            "years": f"{int(g.y.min())}-{int(g.y.max())}", "monitored": int(g.n.sum()), "concluded": conc,
            "violation_rate": viol / conc if conc else float("nan"), "baseline_rate": exp_v,
            "lift": (viol / conc) / exp_v if conc and exp_v else float("nan"), "p": p,
            "coded": coded, "unlawful_rejection_rate": ur / coded if coded else float("nan"),
            "should_have_rejected_rate": sr / coded if coded else float("nan"),
            "eliminated_share": float(g.fixed.sum()) / viol if viol else float("nan"),
            "amcu_n": n_lb, "amcu_rate": amcu / n_lb if n_lb else float("nan"), "amcu_baseline": exp_a,
        })
    df = pd.DataFrame(rows)
    scored = df.concluded >= MIN_N
    # Holm correction across the scored indicators
    ps = df.loc[scored, "p"].sort_values()
    m, holm, run_max = len(ps), {}, 0.0
    for i, (idx, pv) in enumerate(ps.items()):
        run_max = max(run_max, min(1.0, (m - i) * pv))
        holm[idx] = run_max
    df["p_holm"] = pd.Series(holm)
    return df.sort_values(["family", "monitored"], ascending=[True, False])


def comparison(r: dict) -> dict:
    """Year-standardized: monitorings with any indicator, and our cheapest-bid-lost rule, against the baseline."""
    base = r["baseline_year"].set_index("y")
    out = {}
    for key, frame in (("any_indicator", r["any_indicator_year"]), ("cheapest_bid_lost", r["cheapest_lost_year"])):
        g = frame.set_index("y")
        conc, viol = g.conc.sum(), g.viol.sum()
        exp_v = float((g.conc * (base.viol / base.conc).reindex(g.index)).sum() / conc)
        cy = g.loc[g.index.isin(range(2020, 2025))]
        by = base.loc[base.index.isin(range(2020, 2025))]
        out[key] = {"concluded": int(conc), "violation_rate": float(viol / conc), "baseline_rate": exp_v,
                    "unlawful_rejection_rate": float(cy.ur.sum() / cy.coded.sum()) if cy.coded.sum() else None,
                    "baseline_unlawful_rejection": float(by.ur.sum() / by.coded.sum())}
    return out


def main() -> None:
    raw = run()
    df = score(raw["res"])
    comp = comparison(raw["res"])
    df.to_csv(OUT_CSV, index=False, encoding="utf-8")
    OUT_JSON.write_text(json.dumps({"log": raw["log"], "comparison": comp,
                                    "indicators": df.to_dict("records")}, default=float, ensure_ascii=False, indent=1),
                        encoding="utf-8")
    s = df[df.concluded >= MIN_N]
    print(f"{len(df)} indicators seen, {len(s)} with {MIN_N}+ concluded monitorings")
    print(f"  violation rate above its same-year baseline (Holm p < 0.05): {int(((s.lift > 1) & (s.p_holm < .05)).sum())}")
    print(f"  below baseline (Holm p < 0.05): {int(((s.lift < 1) & (s.p_holm < .05)).sum())}")
    print(f"  no clear difference: {int((s.p_holm >= .05).sum())}")
    print("comparison:", json.dumps(comp, default=float))
    print("saved", OUT_JSON)


if __name__ == "__main__":
    main()
