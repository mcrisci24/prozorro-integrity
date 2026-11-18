"""English versions of Ukrainian data values, reusing the console's own rules
(analysis/dashboard/en_names.py): people transliterated (KMU 2010), organizations translated,
regions from a fixed table.

Cost control: SNOWFLAKE.CORTEX.TRANSLATE spends credits, so it is called only when
PIP_ENABLE_CORTEX_TRANSLATE=true. Otherwise names come from the existing translation cache
(data/gold/translation_cache.csv, read-only here) and fall back to transliteration."""
from __future__ import annotations

import sys
import threading
from collections.abc import Iterable

from app.config import settings

_s = settings()
sys.path.insert(0, str(_s.repo_root / "analysis" / "dashboard"))
import en_names as _en  # noqa: E402  (the console's module, reused unchanged)

translit = _en.translit
region_en = _en.region_en
looks_like_person = _en.looks_like_person


class _ReadOnlyTranslator(_en.Translator):
    """The console's Translator, with the cache file never written and Cortex optional."""

    def __init__(self):
        super().__init__(self._cursor, _s.gold / "translation_cache.csv")
        self._lock = threading.Lock()

    def _cursor(self):
        from app.warehouse.snowflake import wh
        conn = wh()._acquire()
        try:
            return conn.cursor()
        finally:
            wh()._release(conn)

    def _fetch(self, texts: list[str]) -> None:
        if not _s.enable_cortex_translate:
            return   # misses fall back to transliteration inside names()
        with self._lock:
            path, self.path = self.path, _s.var / "translation_cache.local.csv"   # never write data/gold
            try:
                super()._fetch(texts)
            finally:
                self.path = path


_tr: _ReadOnlyTranslator | None = None


def translator() -> _ReadOnlyTranslator:
    global _tr
    if _tr is None:
        _tr = _ReadOnlyTranslator()
    return _tr


def names(values: Iterable, en: bool) -> list:
    vals = list(values)
    if not en or not vals:
        return vals
    m = translator().names(vals)
    return [m.get(v, v) for v in vals]


def name(v, en: bool):
    return names([v], en)[0]


def people(values: Iterable, en: bool) -> list:
    return [translit(v) if en and isinstance(v, str) else v for v in values]


def region(v, en: bool):
    """A region label; the live view stores some missing regions as the text 'None', which is treated as missing."""
    if v is None or (isinstance(v, str) and v.strip() in ("", "None", "nan")):
        return None
    return region_en(v) if en else v


def text(values: Iterable[str], en: bool) -> dict:
    vals = [v for v in values if isinstance(v, str)]
    if not en:
        return {v: v for v in vals}
    return translator().text(vals)
