from __future__ import annotations

import platform
import subprocess

from fastapi import APIRouter, Depends, Query

from app.config import PLATFORM_DIR, settings
from app.core.cache import cache
from app.deps import Ctx, ctx, require
from app.services import common
from app.services import search as search_svc
from app.warehouse.snowflake import wh

router = APIRouter(prefix="/api/v1", tags=["core"])


def _git() -> dict:
    try:
        sha = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=PLATFORM_DIR, capture_output=True, text=True,
                             timeout=5).stdout.strip()
        dirty = bool(subprocess.run(["git", "status", "--porcelain", "--", "."], cwd=PLATFORM_DIR, capture_output=True,
                                    text=True, timeout=5).stdout.strip())
        return {"commit": sha, "dirty": dirty}
    except (OSError, subprocess.SubprocessError):
        return {"commit": None, "dirty": None}


@router.get("/health")
def health():
    """Liveness: the process is up. Does not touch the warehouse."""
    return {"ok": True}


@router.get("/ready")
def ready():
    """Readiness: can the API reach the warehouse and the gold files?"""
    s = settings()
    out = {"warehouse_mode": s.warehouse_mode, "gold_dir": s.gold.exists()}
    try:
        out["warehouse"] = wh().ping()
        out["ok"] = out["gold_dir"]
    except Exception as e:  # noqa: BLE001
        out["warehouse"] = {"error": type(e).__name__}
        out["ok"] = False
    return out


@router.get("/meta")
def meta(c: Ctx = Depends(ctx)):
    s = settings()
    return {"anchor": common.anchor(), "fresh": common.freshness(), "version": "0.1.0", "git": _git(),
            "python": platform.python_version(), "warehouse_mode": s.warehouse_mode,
            "cortex_translate": s.enable_cortex_translate, "personal_data": c.viewer.personal_data,
            "warehouse_stats": wh().stats, "cache": {"hits": cache().hits, "misses": cache().misses}}


@router.get("/search")
def search(q: str = Query(..., min_length=1, max_length=200), c: Ctx = Depends(ctx)):
    return search_svc.search(q, c.viewer)


@router.post("/admin/cache/clear")
def clear_cache(c: Ctx = Depends(require("admin"))):
    return {"cleared": cache().clear()}
