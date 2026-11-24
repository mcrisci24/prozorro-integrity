"""Names of every warehouse object and gold file the platform reads, in one place.

These are the same objects the original Streamlit console (analysis/dashboard/app.py) reads;
the platform adds no tables and writes to none of them."""
from __future__ import annotations

import hashlib
import re

DEV = "PROZORRO.DEV"
LB = f"{DEV}.MC_V_LOT_BIDS_LIVE_UNMASKED"       # one row per (tender, lot, bidder), live
CON = f"{DEV}.MC_BID_CONTACTS_LIVE"             # bidder phone/email per tender
OWN = f"{DEV}.MC_V_EDR_OWNERS_LATEST"           # founders, beneficial owners, directors (EDR)
OFF = f"{DEV}.MC_TENDER_OFFICERS_LIVE"          # buyer contact officers per tender
ENT = f"{DEV}.MC_V_EDR_ENTITIES_LATEST"         # EDR entity names (newest load; refresh_live --owners-only)
AMCU = f"{DEV}.MC_V_AMCU_DECISIONS_LATEST"      # AMCU decisions, one row per decision-firm (newest load; refresh_amcu)
AMCU_F = f"{DEV}.MC_V_AMCU_FIRMS"
PAIRS = f"{DEV}.MC_V_STRICT_PAIRS"              # shared-owner firm pairs
FEED = f"{DEV}.MC_FEED_TENDERS"
COVER = f"{DEV}.MC_COVER_BIDDING_V20261029"
GOLD_T = "PROZORRO.GOLD.GOLD_FEATURE_ENRICHED_TENDERS"
MONITORINGS = "PROZORRO.BRONZE.INCOMPLETE_RAW_DOZORRO_MONITORINGS"
API = "https://public-api.prozorro.gov.ua/api/2.5/tenders/"

KEY = "'[^А-ЯІЇЄҐA-Z]'"
PKEY = f"REGEXP_REPLACE(REGEXP_REPLACE(party_norm, ' КЕРІВНИК$', ''), {KEY}, '')"
AMT = "COALESCE(NULLIF(TOTAL_CONTRACT_AMOUNT, 0), WINNING_AWARD_AMOUNT)"
NATIONAL_HHI, NATIONAL_TOP1 = 2067, 0.35   # national medians from the buyer-side study (reported)

IND_SQL = {  # war-critical industries by CPV, as in critical_industries.py and the console
    "defense and security": "(LEFT(cpv, 2) = '35' OR LEFT(cpv, 4) IN ('7971', '7972'))",
    "fuel and energy": "(LEFT(cpv, 2) IN ('09', '65') OR LEFT(cpv, 3) = '311')",
    "food and agriculture": "LEFT(cpv, 2) IN ('15', '03')",
    "medical": "LEFT(cpv, 2) IN ('33', '85')",
    "construction and fortification": "LEFT(cpv, 2) IN ('45', '44', '71')",
    "vehicles, repair and transport": "LEFT(cpv, 2) IN ('34', '50', '60', '63')",
    "communications and IT": "LEFT(cpv, 2) IN ('32', '30', '48', '64', '72')",
    "clothing, kit and supplies": "LEFT(cpv, 2) IN ('18', '39')",
}
IND_UK = {"defense and security": "оборона і безпека", "fuel and energy": "пальне, енергія",
          "food and agriculture": "продукти, агро", "medical": "медицина",
          "construction and fortification": "будівництво, фортифікації", "vehicles, repair and transport": "транспорт, ремонт",
          "communications and IT": "зв'язок, ІТ", "clothing, kit and supplies": "одяг, спорядження, приладдя",
          "other": "інше"}

REGIONS = {  # administrative centers, (lat, lon)
    "Вінницька": (49.233, 28.468), "Волинська": (50.747, 25.325), "Дніпропетровська": (48.465, 35.046),
    "Донецька": (48.015, 37.802), "Житомирська": (50.254, 28.658), "Закарпатська": (48.621, 22.288),
    "Запорізька": (47.838, 35.139), "Івано-Франківська": (48.922, 24.711), "Київська": (49.95, 30.95),
    "м. Київ": (50.450, 30.523), "Кіровоградська": (48.508, 32.262), "Луганська": (48.574, 39.307),
    "Львівська": (49.839, 24.029), "Миколаївська": (46.975, 31.994), "Одеська": (46.482, 30.723),
    "Полтавська": (49.588, 34.551), "Рівненська": (50.619, 26.251), "Сумська": (50.907, 34.798),
    "Тернопільська": (49.553, 25.594), "Харківська": (49.993, 36.230), "Херсонська": (46.635, 32.616),
    "Хмельницька": (49.421, 26.996), "Черкаська": (49.444, 32.059), "Чернівецька": (48.292, 25.935),
    "Чернігівська": (51.498, 31.289), "Крим": (44.952, 34.102), "Севастополь": (44.616, 33.525),
}

FORMS = [("ТОВАРИСТВО З ОБМЕЖЕНОЮ ВІДПОВІДАЛЬНІСТЮ", "ТОВ"), ("ПРИВАТНЕ АКЦІОНЕРНЕ ТОВАРИСТВО", "ПрАТ"),
         ("АКЦІОНЕРНЕ ТОВАРИСТВО", "АТ"), ("ПРИВАТНЕ ПІДПРИЄМСТВО", "ПП"), ("ДЕРЖАВНЕ ПІДПРИЄМСТВО", "ДП"),
         ("КОМУНАЛЬНЕ ПІДПРИЄМСТВО", "КП"), ("ФІЗИЧНА ОСОБА-ПІДПРИЄМЕЦЬ", "ФОП"), ("ФІЗИЧНА ОСОБА - ПІДПРИЄМЕЦЬ", "ФОП")]

TENDER_ID = re.compile(r"[0-9a-f]{32}")
CODE = re.compile(r"\b\d{8}(?:\d{2})?\b")


def codes(text: str) -> list[str]:
    return sorted(set(CODE.findall(text or "")))


def region_xy(region: str | None, salt: str = "") -> tuple[float, float] | None:
    """Same placement as the console: the region's center, jittered deterministically by salt."""
    if not isinstance(region, str):
        return None
    for k, v in REGIONS.items():
        if k in region:
            h = int(hashlib.md5((salt or region).encode(), usedforsecurity=False).hexdigest()[:8], 16)  # map jitter, as in the console
            jx = ((h % 1000) / 1000 - .5) * (.6 if salt else 0)
            jy = (((h // 1000) % 1000) / 1000 - .5) * (.4 if salt else 0)
            return v[0] + jy, v[1] + jx
    return None


def region_name(region: str | None) -> str:
    for k in REGIONS:
        if isinstance(region, str) and k in region:
            return k if k.startswith("м.") or k in ("Крим", "Севастополь") else f"{k} обл."
    return str(region)


def short(name) -> str:
    s = str(name)
    for long_, abbr in FORMS:
        s = re.sub(long_, abbr, s, flags=re.I)
    return s.replace('"', "").replace("«", "").replace("»", "").strip()[:36]


def name_key(s) -> str:
    return re.sub(r"[^А-ЯІЇЄҐA-Z]", "", str(s).upper().replace(" КЕРІВНИК", ""))


def is_person_code(code: str | None) -> bool:
    """10-digit RNOKPP = a natural person (sole trader); 8-digit EDRPOU = a legal entity."""
    return isinstance(code, str) and len(code) == 10
