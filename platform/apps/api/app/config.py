"""Central, non-secret configuration. Secrets come from the environment or from files the
app generates under var/ (git-ignored); nothing secret is ever hard-coded (project rule 4)."""
from __future__ import annotations

import secrets
from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

API_DIR = Path(__file__).resolve().parents[1]          # platform/apps/api
PLATFORM_DIR = API_DIR.parents[1]                       # platform/
DEFAULT_REPO = PLATFORM_DIR.parent                      # the research repository


PLANS: dict[str, dict] = {
    # Billing is not wired to any payment provider; plans only set limits (see docs/COMMERCIAL_READINESS.md).
    "free": dict(name="Free", investigations_per_day=25, watchlist_items=10, seats=1, exports=False,
                 api_access=False, personal_data=False),
    "pro": dict(name="Professional", investigations_per_day=500, watchlist_items=500, seats=5, exports=True,
                api_access=True, personal_data=True),
    "enterprise": dict(name="Enterprise", investigations_per_day=100_000, watchlist_items=100_000, seats=500,
                       exports=True, api_access=True, personal_data=True),
}


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="PIP_", env_file=str(API_DIR / ".env"), extra="ignore")

    env: Literal["local", "test", "staging", "production"] = "local"
    repo_root: Path = DEFAULT_REPO

    # warehouse
    warehouse_mode: Literal["live", "offline"] = "live"
    snowflake_connection: str = "prozorro"          # profile in ~/.snowflake/connections.toml
    query_timeout_s: int = 180
    warehouse_pool: int = 6

    # caching
    cache_ttl_s: int = 6 * 3600
    cache_dir: Path = API_DIR / "var" / "cache"
    redis_url: str | None = None

    # application database (users, orgs, watchlists, saved investigations)
    database_url: str = f"sqlite:///{(API_DIR / 'var' / 'app.db').as_posix()}"

    # auth
    jwt_secret: str | None = None
    jwt_ttl_minutes: int = 12 * 60
    allow_signup: bool = True
    cookie_secure: bool = False

    # cost and privacy switches (all off unless deliberately enabled)
    enable_cortex_translate: bool = False   # SNOWFLAKE.CORTEX.TRANSLATE costs credits; cache + transliteration otherwise
    personal_data_enabled: bool = True      # names of officers/founders/convicted; also gated per plan and role
    billing_enabled: bool = False           # no payment provider is configured; must stay False

    cors_origins: list[str] = Field(default_factory=lambda: ["http://localhost:3000", "http://127.0.0.1:3000"])

    @property
    def gold(self) -> Path:
        return self.repo_root / "data" / "gold"

    @property
    def silver(self) -> Path:
        return self.repo_root / "data" / "silver"

    @property
    def var(self) -> Path:
        return API_DIR / "var"

    def secret(self) -> str:
        """JWT secret: env var, else a random one generated once into var/ (git-ignored)."""
        if self.jwt_secret:
            return self.jwt_secret
        p = self.var / "jwt_secret"
        if not p.exists():
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(secrets.token_urlsafe(48), encoding="utf-8")
        return p.read_text(encoding="utf-8").strip()


@lru_cache
def settings() -> Settings:
    s = Settings()
    if s.billing_enabled:
        raise RuntimeError("billing_enabled=True but no payment provider is configured; see docs/COMMERCIAL_READINESS.md")
    s.cache_dir.mkdir(parents=True, exist_ok=True)
    return s
