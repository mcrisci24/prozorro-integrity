"""Facts several sections share: the data anchor date, feed freshness, and a buyer's spend profile."""
from __future__ import annotations

import re

import pandas as pd

from app.data.sources import AMT, FEED, GOLD_T, LB, STUDY_A_HHI, STUDY_A_TOP1
from app.warehouse.snowflake import wh


def anchor() -> str:
    """Newest tender date in the live lot data; every 'last N days' window counts back from it."""
    return str(wh().cached(f"SELECT MAX(event_date)::DATE::STRING AS d FROM {LB}", tag="anchor", ttl=3600).iloc[0]["d"])


def freshness() -> str:
    try:
        f = wh().cached(f"SELECT MAX(fetched_at)::STRING AS f FROM {FEED}", tag="freshness", ttl=900).iloc[0]["f"]
        return str(f)[:16]
    except Exception:  # noqa: BLE001
        return "?"


def buyer_spend(buyer: str) -> pd.DataFrame:
    """One buyer's awarded money by supplier, 2018 to 2025, nominal UAH; direct = reporting or negotiation.
    Same query as the console (checked there on 17 Nov 2026 against Case A, 02142359)."""
    if not re.fullmatch(r"\d{8}", str(buyer or "")):
        return pd.DataFrame(columns=["sup", "v", "d", "n", "share"])
    df = wh().cached(f"""SELECT WINNING_SUPPLIER_EDRPOU AS sup, SUM({AMT}) AS v,
                        SUM(IFF(PROCUREMENT_METHOD_TYPE IN ('reporting', 'negotiation', 'negotiation.quick'), {AMT}, 0)) AS d,
                        COUNT(*) AS n
                 FROM {GOLD_T}
                 WHERE PROCURER_EDRPOU = %(b)s AND WINNING_SUPPLIER_EDRPOU IS NOT NULL
                   AND STATUS NOT IN ('cancelled', 'unsuccessful') AND YEAR(DATE_CREATED) BETWEEN 2018 AND 2025
                 GROUP BY 1""", {"b": buyer}, tag="buyer_spend", ttl=24 * 3600)
    for c in ("v", "d"):
        df[c] = pd.to_numeric(df[c]).fillna(0.0)
    df["n"] = pd.to_numeric(df["n"])
    df = df[df["v"] > 0].sort_values("v", ascending=False).reset_index(drop=True)
    tot = df["v"].sum()
    df["share"] = df["v"] / tot if tot else 0.0
    return df


def buyer_lens(df: pd.DataFrame, winners=()) -> dict | None:
    """Peter's buyer numbers (Study A): concentration, largest supplier, direct awards, winner's rank."""
    if not len(df):
        return None
    tot = float(df["v"].sum())
    out = {"total": tot, "hhi": float(((df["share"] * 100) ** 2).sum()), "top1": float(df["share"].iloc[0]),
           "direct": float(df["d"].sum() / tot) if tot else 0.0, "national_hhi": STUDY_A_HHI,
           "national_top1": STUDY_A_TOP1, "suppliers": int(len(df)), "winner_rank": None, "winner_share": None}
    hit = df.index[df["sup"].isin(list(winners))]
    if len(hit):
        r = int(hit[0])
        out["winner_rank"] = r + 1
        out["winner_share"] = float(df.at[r, "share"])
    return out
