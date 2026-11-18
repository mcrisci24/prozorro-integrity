"""Read-only access to the research outputs in data/gold and data/silver.

Files are loaded once per process and reloaded only when their modification time changes.
Nothing here writes to data/ (the research datasets are never modified by the platform)."""
from __future__ import annotations

import threading
from pathlib import Path

import pandas as pd

from app.config import settings

_lock = threading.Lock()
_frames: dict[tuple, tuple[float, pd.DataFrame]] = {}


class GoldFileMissing(FileNotFoundError):
    pass


def read(name: str, layer: str = "gold", **kw) -> pd.DataFrame:
    s = settings()
    root: Path = s.gold if layer == "gold" else s.silver
    p = root / name
    if not p.exists():
        raise GoldFileMissing(f"{layer}/{name} is missing; regenerate it with the analysis pipeline (analysis/run.py)")
    mt = p.stat().st_mtime
    key = (layer, name, tuple(sorted((k, str(v)) for k, v in kw.items())))
    with _lock:
        hit = _frames.get(key)
        if hit and hit[0] == mt:
            return hit[1]
    df = pd.read_csv(p, **kw)
    with _lock:
        _frames[key] = (mt, df)
    return df


def exists(name: str, layer: str = "gold") -> bool:
    s = settings()
    return ((s.gold if layer == "gold" else s.silver) / name).exists()


# The research files keep British column names; the platform speaks American English from here on.
_AMERICAN = {"favoured": "favored"}


# ---- the specific frames, with the dtypes the console uses -----------------------------
def successors() -> pd.DataFrame:
    return read("successor_firms.csv", dtype={"edrpou": str, "successors": str}) if exists("successor_firms.csv") \
        else pd.DataFrame()


def review_scores() -> pd.DataFrame:
    if not exists("review_score.csv"):
        return pd.DataFrame(columns=["score"])
    return read("review_score.csv", dtype={"edrpou": str, "first_d": str}).rename(columns=_AMERICAN).set_index("edrpou")


def sole_trader_links() -> pd.DataFrame:
    return read("sole_trader_links.csv", dtype=str)


def buyer_supplier_favoritism() -> pd.DataFrame:
    return read("buyer_supplier_favouritism.csv", dtype={"buyer_id": str, "edrpou": str}).rename(columns=_AMERICAN)


def officer_favored() -> pd.DataFrame:
    return read("officer_favoured.csv", dtype={"edrpou": str, "main_buyer": str})
