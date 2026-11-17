"""Read-only Snowflake access.

Rules enforced here rather than trusted to callers (CLAUDE.md rules 4-6):
  * credentials come only from the ~/.snowflake/connections.toml profile; nothing is passed in code;
  * only SELECT / WITH statements are executed, anything else raises before reaching the warehouse;
  * every value is a bound parameter (pyformat, client-side escaping), never string-formatted;
  * every statement carries a QUERY_TAG and a statement timeout, and is logged with its query id,
    duration and row count.
"""
from __future__ import annotations

import logging
import queue
import re
import threading
import time
from collections.abc import Iterable
from typing import Any

import pandas as pd

from app.config import settings
from app.core.cache import cache, key_of

logger = logging.getLogger("warehouse")

_READ_ONLY = re.compile(r"^\s*(--[^\n]*\n\s*)*(SELECT|WITH)\b", re.I | re.S)
_FORBIDDEN = re.compile(r"\b(INSERT|UPDATE|DELETE|MERGE|CREATE|ALTER|DROP|TRUNCATE|GRANT|REVOKE|COPY|PUT|CALL)\b\s", re.I)


class WarehouseUnavailable(RuntimeError):
    """Raised when the warehouse is offline or unreachable; routes turn it into a 503 with a remedy."""


class WarehouseQueryError(RuntimeError):
    pass


def in_list(prefix: str, values: Iterable[Any], params: dict) -> str:
    """Expand an IN list into bound placeholders: in_list('c', ['1','2'], p) -> '%(c0)s, %(c1)s'."""
    vals = list(dict.fromkeys(values))
    if not vals:
        params[f"{prefix}_empty"] = "\u0000"   # matches nothing
        return f"%({prefix}_empty)s"
    for i, v in enumerate(vals):
        params[f"{prefix}{i}"] = v
    return ", ".join(f"%({prefix}{i})s" for i in range(len(vals)))


class Warehouse:
    def __init__(self):
        self.s = settings()
        self._pool: queue.LifoQueue = queue.LifoQueue()
        self._created = 0
        self._lock = threading.Lock()
        self.stats = {"queries": 0, "seconds": 0.0, "errors": 0}

    # ------------------------------------------------------------------ connections
    def _new_conn(self):
        if self.s.warehouse_mode == "offline":
            raise WarehouseUnavailable("warehouse_mode=offline")
        try:
            import snowflake.connector
            conn = snowflake.connector.connect(connection_name=self.s.snowflake_connection,
                                               application="prozorro_integrity_platform",
                                               client_session_keep_alive=True, login_timeout=30)
        except Exception as e:  # noqa: BLE001 - surface any login failure as "unavailable"
            raise WarehouseUnavailable(f"cannot connect with profile '{self.s.snowflake_connection}': "
                                       f"{type(e).__name__}") from e
        cur = conn.cursor()
        cur.execute(f"ALTER SESSION SET STATEMENT_TIMEOUT_IN_SECONDS = {int(self.s.query_timeout_s)}, "
                    "QUERY_TAG = 'prozorro_integrity_platform'")
        cur.close()
        return conn

    def _acquire(self):
        try:
            return self._pool.get_nowait()
        except queue.Empty:
            pass
        with self._lock:
            if self._created < self.s.warehouse_pool:
                self._created += 1
                try:
                    return self._new_conn()
                except Exception:
                    self._created -= 1
                    raise
        return self._pool.get(timeout=self.s.query_timeout_s)

    def _release(self, conn, broken: bool = False):
        if broken:
            try:
                conn.close()
            except Exception:  # noqa: BLE001
                pass
            with self._lock:
                self._created -= 1
            return
        self._pool.put(conn)

    # ------------------------------------------------------------------ queries
    def query(self, sql: str, params: dict | None = None, tag: str = "adhoc") -> pd.DataFrame:
        if not _READ_ONLY.match(sql) or _FORBIDDEN.search(sql):
            raise WarehouseQueryError("only read-only SELECT/WITH statements are allowed")
        for attempt in (1, 2):
            conn = self._acquire()
            t0 = time.perf_counter()
            try:
                cur = conn.cursor()
                cur.execute(f"ALTER SESSION SET QUERY_TAG = 'pip:{tag}'")
                cur.execute(sql, params or None)
                rows = cur.fetchall()
                cols = [c[0].lower() for c in cur.description]
                qid = cur.sfqid
                cur.close()
                dur = time.perf_counter() - t0
                self.stats["queries"] += 1
                self.stats["seconds"] += dur
                logger.info("query", extra={"fields": {"tag": tag, "query_id": qid, "seconds": round(dur, 3),
                                                      "rows": len(rows)}})
                self._release(conn)
                return pd.DataFrame(rows, columns=cols)
            except Exception as e:  # noqa: BLE001
                msg = str(e).lower()
                expired = any(s in msg for s in ("390114", "expired", "session no longer exists", "connection is closed"))
                self._release(conn, broken=expired)
                self.stats["errors"] += 1
                logger.warning("query_failed", extra={"fields": {"tag": tag, "error": type(e).__name__,
                                                                 "detail": str(e)[:300], "attempt": attempt}})
                if expired and attempt == 1:
                    continue
                raise WarehouseQueryError(f"{tag}: {type(e).__name__}: {str(e)[:200]}") from e
        raise WarehouseQueryError(tag)

    def cached(self, sql: str, params: dict | None = None, tag: str = "adhoc", ttl: int | None = None) -> pd.DataFrame:
        """query() through the shared result cache; returns a DataFrame either way."""
        k = key_of("sql", sql, params or {})
        recs = cache().get_or_set(k, lambda: _to_records(self.query(sql, params, tag)), ttl)
        return pd.DataFrame(recs["rows"], columns=recs["cols"])

    def ping(self) -> dict:
        t0 = time.perf_counter()
        df = self.query("SELECT CURRENT_ROLE() AS role, CURRENT_WAREHOUSE() AS wh", tag="ping")
        return {"role": df.iloc[0]["role"], "warehouse": df.iloc[0]["wh"], "seconds": round(time.perf_counter() - t0, 3)}


def _to_records(df: pd.DataFrame) -> dict:
    out = df.astype(object).where(pd.notna(df), None)
    rows = []
    for r in out.itertuples(index=False):
        rows.append([v.isoformat() if hasattr(v, "isoformat") else (float(v) if _is_decimal(v) else v) for v in r])
    return {"cols": list(df.columns), "rows": rows}


def _is_decimal(v) -> bool:
    return type(v).__name__ == "Decimal"


_wh: Warehouse | None = None


def wh() -> Warehouse:
    global _wh
    if _wh is None:
        _wh = Warehouse()
    return _wh
