# © 2026 Mark Crisci. All rights reserved. Proprietary and confidential; see LICENSE.
"""Value estimate: money at stake where the cheapest bid lost, and how much of it DASU confirms.

What a buyer, DASU or Ukraine as a whole could gain from the Tender X-ray, measured only
where money can be measured: the 'cheapest bid lost' check. On a lot where the cheapest bid
lost, the buyer pays the winner's price instead of the cheapest; the difference is the
GAP. The gap is not a loss: the cheaper bid is often lawfully rejected. It becomes an
overpayment only where the rejection was unlawful, and DASU records that finding
(rejectionOfBidsNotByLaw) in its monitoring conclusions, 2020 to 2024.

  1. Every fully priced competitive lot (2+ bidders, every bid priced, a winner): the gap,
     counted only where the winner is at most twice the cheapest bid (larger premiums are
     mostly placeholder or erroneous bids).
  2. Totals by year and by buyer kind (OCDS procuringEntity.kind: general, special, defense,
     authority, central, social, other) and for defense CPV codes.
  3. DASU validation: tenders monitored in 2020-2024 (the years with violation codes), the
     unlawful-rejection rate in flagged vs unflagged tenders, the gap in tenders where DASU
     found it, and whether DASU recorded the violation as eliminated.
  4. The estimate: annual gap by buyer kind x the share of gap DASU confirms as unlawful
     rejection in audited tenders x a selection discount (1, 1/2, 1/4), because DASU audits
     tenders it already suspects.

Aggregates only; nothing is written to the warehouse. Output: data/gold/value_at_stake.json.

    py -3.12 analysis/run.py value_at_stake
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

OUT = GOLD / "value_at_stake.json"
LB = "PROZORRO.DEV.MC_V_LOT_BIDS_LIVE_UNMASKED"
MON = "PROZORRO.BRONZE.INCOMPLETE_RAW_DOZORRO_MONITORINGS"
DEF = "(LEFT(cpv, 2) = '35' OR LEFT(cpv, 4) IN ('7971', '7972'))"
CODED_YEARS = (2020, 2024)          # DASU recorded rejectionOfBidsNotByLaw only in these years
RECENT = (2023, 2025)               # full years after the lot-bid view reached national coverage
DISCOUNTS = (1.0, 0.5, 0.25)

L = f"""l AS (
  SELECT tid, lot_id, ANY_VALUE(event_date)::DATE AS d, COALESCE(ANY_VALUE(buyer_kind), '(none)') AS kind,
         ANY_VALUE(cpv) AS cpv, ANY_VALUE(n_bidders) AS nb,
         MAX(IFF(edrpou = winner, amount, NULL)) AS w, MIN(amount) AS m, COUNT(amount) AS na
  FROM {LB} WHERE n_bidders >= 2 AND winner IS NOT NULL
  GROUP BY 1, 2 HAVING na = nb AND w IS NOT NULL AND m > 0)"""
UR = "ARRAY_CONTAINS('rejectionOfBidsNotByLaw'::VARIANT, COALESCE(RAW_DATA:conclusion:violationType, ARRAY_CONSTRUCT()))"
RES = "RAW_DATA:eliminationResolution:result::STRING"
MO = f"""mo AS (
  SELECT RAW_DATA:tender_id::STRING AS tid,
         MAX(IFF(ARRAY_SIZE(RAW_DATA:conclusion:violationType) > 0, 1, 0)) AS coded,
         MAX(IFF(RAW_DATA:conclusion IS NOT NULL, 1, 0)) AS concluded,
         MAX(IFF(RAW_DATA:conclusion:violationOccurred::BOOLEAN, 1, 0)) AS viol,
         MAX(IFF({UR}, 1, 0)) AS ur,
         MAX(IFF({UR} AND {RES} = 'completely', 1, 0)) AS ur_fixed
  FROM {MON}
  WHERE YEAR(RAW_DATA:dateCreated::TIMESTAMP_TZ) BETWEEN {CODED_YEARS[0]} AND {CODED_YEARS[1]}
  GROUP BY 1)"""
T = f"""t AS (
  SELECT tid, MAX(IFF(w > m, 1, 0)) AS flag, SUM(IFF(w > m AND w <= 2 * m, w - m, 0)) AS gap,
         ANY_VALUE(kind) AS kind, MAX(IFF({DEF}, 1, 0)) AS def, MIN(YEAR(d)) AS y FROM l GROUP BY 1)"""

Q = {
    "by_year_kind": f"""WITH {L}
      SELECT YEAR(d) AS y, kind, IFF({DEF}, 1, 0) AS def, COUNT(*) AS lots, COUNT_IF(w > m) AS lost,
             SUM(w) AS w_sum, SUM(IFF(w > m AND w <= 2 * m, w - m, 0)) AS gap,
             SUM(IFF(w > m, w - m, 0)) AS gap_uncapped, COUNT_IF(w > 2 * m) AS lost_over_2x
      FROM l GROUP BY 1, 2, 3""",
    "gap_distribution": f"""WITH {L}
      SELECT COUNT(*) AS n, APPROX_PERCENTILE(w - m, .5) AS p50, APPROX_PERCENTILE(w - m, .9) AS p90,
             APPROX_PERCENTILE(w - m, .99) AS p99, MAX(w - m) AS mx, APPROX_PERCENTILE(w / m - 1, .5) AS prem50
      FROM l WHERE w > m AND w <= 2 * m""",
    "dasu": f"""WITH {L}, {MO}, {T}
      SELECT flag, kind, def, COUNT(*) AS tenders, COUNT_IF(mo.tid IS NOT NULL) AS monitored,
             COUNT_IF(concluded = 1) AS concluded, COUNT_IF(coded = 1) AS coded, COUNT_IF(viol = 1) AS viol, COUNT_IF(ur = 1) AS ur,
             COUNT_IF(ur_fixed = 1) AS ur_fixed, SUM(IFF(coded = 1, gap, 0)) AS gap_coded,
             SUM(IFF(ur = 1, gap, 0)) AS gap_ur, SUM(IFF(ur_fixed = 1, gap, 0)) AS gap_ur_fixed
      FROM t LEFT JOIN mo ON mo.tid = t.tid GROUP BY 1, 2, 3""",
    "ur_gap": f"""WITH {L}, {MO}, {T}
      SELECT COUNT(*) AS n, APPROX_PERCENTILE(gap, .5) AS p50, AVG(gap) AS mean, SUM(gap) AS tot,
             MAX(gap) AS mx
      FROM t JOIN mo ON mo.tid = t.tid WHERE mo.ur = 1 AND t.flag = 1 AND t.gap > 0""",
    "ur_top": f"""WITH {L}, {MO}, {T}
      SELECT t.tid, t.kind, t.gap FROM t JOIN mo ON mo.tid = t.tid WHERE mo.ur = 1 AND t.flag = 1
      ORDER BY t.gap DESC LIMIT 5""",
    "unaudited": f"""WITH {L}, {T},
      ever AS (SELECT DISTINCT RAW_DATA:tender_id::STRING AS tid FROM {MON})
      SELECT t.kind, COUNT(*) AS flagged, COUNT_IF(ever.tid IS NOT NULL) AS audited, SUM(t.gap) AS gap,
             SUM(IFF(ever.tid IS NULL, t.gap, 0)) AS gap_unaudited
      FROM t LEFT JOIN ever ON ever.tid = t.tid
      WHERE t.flag = 1 AND t.y BETWEEN {RECENT[0]} AND {RECENT[1]} GROUP BY 1""",
    "stages_2024": f"""SELECT ARRAY_TO_STRING(RAW_DATA:procuringStages, ',') AS stages, COUNT(*) AS monitorings
      FROM {MON} WHERE YEAR(RAW_DATA:dateCreated::TIMESTAMP_TZ) = 2024 GROUP BY 1""",
    "ur_by_stage": f"""SELECT ARRAY_CONTAINS('contracting'::VARIANT, RAW_DATA:procuringStages) AS at_contract,
             COUNT(*) AS ur, COUNT_IF({RES} = 'completely') AS eliminated
      FROM {MON} WHERE {UR} GROUP BY 1""",
    "dasu_by_year": f"""SELECT YEAR(RAW_DATA:dateCreated::TIMESTAMP_TZ) AS y, COUNT(*) AS monitorings,
             COUNT_IF(RAW_DATA:conclusion:violationOccurred::BOOLEAN) AS viol, COUNT_IF({UR}) AS ur,
             COUNT_IF({RES} = 'completely') AS eliminated
      FROM {MON} GROUP BY 1""",
}


def run() -> dict:
    c = snowflake.connector.connect(connection_name="prozorro", application="mark_value_at_stake",
                                    session_parameters={"QUERY_TAG": "value_at_stake",
                                                        "STATEMENT_TIMEOUT_IN_SECONDS": 900})
    cur, res, log = c.cursor(), {}, []
    for k, sql in Q.items():
        t0 = time.time()
        cur.execute(sql)
        cols = [d[0].lower() for d in cur.description]
        res[k] = [dict(zip(cols, r)) for r in cur.fetchall()]
        log.append({"query": k, "qid": cur.sfqid, "sec": round(time.time() - t0, 1), "rows": len(res[k])})
        print(log[-1], flush=True)
    c.close()
    return {"log": log, "res": res}


def frame(rows) -> pd.DataFrame:
    df = pd.DataFrame(rows)
    for col in df.columns:
        if col not in ("kind", "tid"):
            df[col] = pd.to_numeric(df[col])
    return df


def estimate(raw: dict) -> dict:
    r = raw["res"]
    y = frame(r["by_year_kind"])
    d = frame(r["dasu"])
    years = RECENT[1] - RECENT[0] + 1
    recent = y[y.y.between(*RECENT)]

    per_year = y.groupby("y")[["lots", "lost", "w_sum", "gap", "gap_uncapped", "lost_over_2x"]].sum()
    kind_year = recent.groupby("kind")[["lots", "lost", "w_sum", "gap"]].sum() / years
    defense_cpv_year = recent[recent["def"] == 1][["lots", "lost", "w_sum", "gap"]].sum() / years

    flagged = d[d.flag == 1]
    pooled = flagged[["coded", "ur", "ur_fixed", "gap_coded", "gap_ur", "gap_ur_fixed"]].sum()
    pooled_share = pooled.gap_ur / pooled.gap_coded
    by_kind = flagged.groupby("kind")[["monitored", "coded", "ur", "ur_fixed", "gap_coded", "gap_ur"]].sum()
    by_kind["ur_rate"] = by_kind.ur / by_kind.coded
    by_kind["share"] = by_kind.gap_ur / by_kind.gap_coded
    # too few audited tenders to trust a kind's own share: fall back to the pooled share
    by_kind["share_used"] = by_kind.share.where(by_kind.coded >= 30, pooled_share)

    top = frame(r["ur_top"]).iloc[0]
    by_kind["share_wo_top"] = by_kind.share_used
    k0 = top["kind"]
    if by_kind.coded.get(k0, 0) >= 30:
        by_kind.loc[k0, "share_wo_top"] = (by_kind.gap_ur[k0] - top.gap) / (by_kind.gap_coded[k0] - top.gap)
    un_a = frame(r["unaudited"]).set_index("kind")
    rows = []
    for kind, g in kind_year.iterrows():
        share = by_kind.share_used.get(kind, pooled_share)
        gu = un_a.gap_unaudited.get(kind, 0) / years
        sw = by_kind.share_wo_top.get(kind, pooled_share)
        rows.append({"kind": kind, "gap_per_year": g.gap, "won_value_per_year": g.w_sum,
                     "audited_flagged": int(by_kind.coded.get(kind, 0)), "ur_found": int(by_kind.ur.get(kind, 0)),
                     "share_used": share, "share_wo_top": by_kind.share_wo_top.get(kind, pooled_share),
                     **{f"est_{a}": g.gap * share * a for a in DISCOUNTS},
                     **{f"est_wo_top_{a}": g.gap * sw * a for a in DISCOUNTS},
                     "gap_unaudited_per_year": gu, "flagged_audited_share": un_a.audited.get(kind, 0) / max(un_a.flagged.get(kind, 1), 1),
                     **{f"new_{a}": gu * share * a for a in DISCOUNTS},
                     **{f"new_wo_top_{a}": gu * sw * a for a in DISCOUNTS}})
    kinds = pd.DataFrame(rows).sort_values("gap_per_year", ascending=False)

    un = d[d.flag == 0][["coded", "ur"]].sum()
    ug = frame(r["ur_gap"]).iloc[0]
    rate_f, rate_u = pooled.ur / pooled.coded, un.ur / un.coded
    per_1000 = {"ur_rate_flagged": rate_f, "ur_rate_unflagged": rate_u,
                "extra_findings": 1000 * (rate_f - rate_u),
                "identified_mean": 1000 * (rate_f - rate_u) * ug["mean"],
                "identified_median": 1000 * (rate_f - rate_u) * ug["p50"],
                "identified_mean_wo_top": 1000 * (rate_f - rate_u) * (ug["tot"] - top.gap) / (ug["n"] - 1),
                "eliminated_share_of_gap": pooled.gap_ur_fixed / pooled.gap_ur,
                "eliminated_share_of_findings": pooled.ur_fixed / pooled.ur}
    viol = d.groupby("flag")[["concluded", "viol"]].sum()
    monitored = d.groupby("flag")[["tenders", "monitored"]].sum()
    return {
        "per_year": per_year.reset_index().to_dict("records"),
        "kinds": kinds.to_dict("records"),
        "dasu_by_kind": by_kind.reset_index().to_dict("records"),
        "defense_cpv_per_year": defense_cpv_year.to_dict(),
        "pooled": {**pooled.to_dict(), "share": pooled_share},
        "ur_gap": ug.to_dict(),
        "per_1000_monitorings": per_1000,
        "violation_rate_by_flag": (viol.viol / viol.concluded).to_dict(),
        "monitoring_rate_by_flag": (monitored.monitored / monitored.tenders).to_dict(),
        "national": {**{f"est_{a}": float(kinds[f"est_{a}"].sum()) for a in DISCOUNTS},
                     **{f"est_wo_top_{a}": float(kinds[f"est_wo_top_{a}"].sum()) for a in DISCOUNTS},
                     **{f"new_{a}": float(kinds[f"new_{a}"].sum()) for a in DISCOUNTS},
                     **{f"new_wo_top_{a}": float(kinds[f"new_wo_top_{a}"].sum()) for a in DISCOUNTS},
                     "gap_unaudited_per_year": float(kinds.gap_unaudited_per_year.sum())},
        "ur_top": r["ur_top"],
        "gap_distribution": r["gap_distribution"][0],
        "dasu_by_year": r["dasu_by_year"],
        "stages_2024": r["stages_2024"],
        "ur_by_stage": r["ur_by_stage"],
    }


def main() -> None:
    raw = run()
    est = estimate(raw)
    OUT.write_text(json.dumps({"log": raw["log"], "estimate": est}, default=float, ensure_ascii=False, indent=1),
                   encoding="utf-8")
    bn = 1e9
    print(f"national gap per year {RECENT}: "
          f"{sum(k['gap_per_year'] for k in est['kinds']) / bn:.2f} bn UAH; "
          f"confirmed-share estimate {est['national']['est_0.25'] / bn:.2f} to {est['national']['est_1.0'] / bn:.2f} bn UAH")
    p = est["per_1000_monitorings"]
    print(f"per 1,000 monitorings moved to flagged tenders: {p['extra_findings']:.0f} more unlawful-rejection findings, "
          f"{p['identified_median'] / 1e6:.0f} to {p['identified_mean'] / 1e6:.0f} million UAH identified")
    print("saved", OUT)


if __name__ == "__main__":
    main()
