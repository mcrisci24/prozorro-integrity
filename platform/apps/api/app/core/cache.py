"""Result cache for expensive warehouse queries.

Two tiers: an in-process dict (fast, per worker) and a shared tier that is Redis when
PIP_REDIS_URL is set and a JSON-on-disk store otherwise, so a restart of the local dev
server does not re-run 30-second Snowflake aggregates. Values must be JSON-serialisable
(DataFrames are stored as records by the warehouse layer)."""
from __future__ import annotations

import hashlib
import json
import logging
import threading
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

from app.config import settings

logger = logging.getLogger("cache")


def key_of(*parts: Any) -> str:
    return hashlib.sha256(json.dumps(parts, sort_keys=True, default=str).encode()).hexdigest()[:40]


class _Disk:
    def __init__(self, root: Path):
        self.root = root
        root.mkdir(parents=True, exist_ok=True)

    def get(self, k: str) -> Any | None:
        p = self.root / f"{k}.json"
        if not p.exists():
            return None
        try:
            blob = json.loads(p.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return None
        if blob["exp"] < time.time():
            return None
        return blob["v"]

    def set(self, k: str, v: Any, ttl: int) -> None:
        tmp = self.root / f"{k}.tmp"
        tmp.write_text(json.dumps({"exp": time.time() + ttl, "v": v}, ensure_ascii=False, default=str), encoding="utf-8")
        tmp.replace(self.root / f"{k}.json")

    def clear(self) -> int:
        n = 0
        for p in self.root.glob("*.json"):
            p.unlink(missing_ok=True)
            n += 1
        return n


class _Redis:
    def __init__(self, url: str):
        import redis  # optional dependency
        self.r = redis.Redis.from_url(url)

    def get(self, k: str) -> Any | None:
        v = self.r.get(f"pip:{k}")
        return None if v is None else json.loads(v)

    def set(self, k: str, v: Any, ttl: int) -> None:
        self.r.setex(f"pip:{k}", ttl, json.dumps(v, ensure_ascii=False, default=str))

    def clear(self) -> int:
        keys = list(self.r.scan_iter("pip:*"))
        return self.r.delete(*keys) if keys else 0


class Cache:
    def __init__(self):
        s = settings()
        self.shared = _Redis(s.redis_url) if s.redis_url else _Disk(s.cache_dir)
        self.mem: dict[str, tuple[float, Any]] = {}
        self.locks: dict[str, threading.Lock] = {}
        self.glock = threading.Lock()
        self.hits = self.misses = 0

    def _lock(self, k: str) -> threading.Lock:
        with self.glock:
            return self.locks.setdefault(k, threading.Lock())

    def get_or_set(self, k: str, fn: Callable[[], Any], ttl: int | None = None) -> Any:
        ttl = ttl or settings().cache_ttl_s
        now = time.time()
        hit = self.mem.get(k)
        if hit and hit[0] > now:
            self.hits += 1
            return hit[1]
        with self._lock(k):  # one computation per key, concurrent callers wait for it
            hit = self.mem.get(k)
            if hit and hit[0] > time.time():
                self.hits += 1
                return hit[1]
            v = self.shared.get(k)
            if v is None:
                self.misses += 1
                v = fn()
                self.shared.set(k, v, ttl)
            else:
                self.hits += 1
            self.mem[k] = (time.time() + min(ttl, 900), v)
            return v

    def clear(self) -> int:
        self.mem.clear()
        return self.shared.clear()


_cache: Cache | None = None


def cache() -> Cache:
    global _cache
    if _cache is None:
        _cache = Cache()
    return _cache
