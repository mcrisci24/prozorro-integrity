"""Prozorro integrity platform API.

    cd platform/apps/api
    .venv\\Scripts\\python -m uvicorn app.main:app --port 8000
"""
from __future__ import annotations

import logging
import time
import uuid

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware

from app.config import settings
from app.core import logging as jlog
from app.core.jsonx import JSONX, BadInput, register_numpy_encoders
from app.data.gold import GoldFileMissing
from app.db.session import init_db
from app.warehouse.snowflake import WarehouseQueryError, WarehouseUnavailable

jlog.setup()
register_numpy_encoders()
logger = logging.getLogger("api")

app = FastAPI(title="Prozorro Integrity Platform API", version="0.1.0", default_response_class=JSONX,
              description="Every flag is a reason to look closer, not proof of guilt and not a probability of corruption.")
app.add_middleware(GZipMiddleware, minimum_size=2048)
app.add_middleware(CORSMiddleware, allow_origins=settings().cors_origins, allow_credentials=True,
                   allow_methods=["*"], allow_headers=["*"])


@app.middleware("http")
async def request_log(request: Request, call_next):
    rid = request.headers.get("x-request-id") or uuid.uuid4().hex[:12]
    tok = jlog.request_id.set(rid)
    t0 = time.perf_counter()
    try:
        resp = await call_next(request)
    finally:
        jlog.request_id.reset(tok)
    dur = time.perf_counter() - t0
    resp.headers["x-request-id"] = rid
    resp.headers["server-timing"] = f"app;dur={dur * 1000:.0f}"
    resp.headers["x-content-type-options"] = "nosniff"
    resp.headers["referrer-policy"] = "same-origin"
    logger.info("request", extra={"fields": {"request_id": rid, "method": request.method, "path": request.url.path,
                                            "status": resp.status_code, "ms": round(dur * 1000)}})
    return resp


@app.exception_handler(WarehouseUnavailable)
async def _wh_down(_: Request, e: WarehouseUnavailable):
    return JSONX({"detail": "the warehouse is unavailable", "reason": str(e),
                  "remedy": "check the 'prozorro' profile in ~/.snowflake/connections.toml and the RSA key it names, "
                            "or set PIP_WAREHOUSE_MODE=live"}, status_code=503)


@app.exception_handler(WarehouseQueryError)
async def _wh_err(_: Request, e: WarehouseQueryError):
    return JSONX({"detail": "a warehouse query failed", "reason": str(e)[:300]}, status_code=502)


@app.exception_handler(GoldFileMissing)
async def _gold(_: Request, e: GoldFileMissing):
    return JSONX({"detail": str(e)}, status_code=503)


@app.exception_handler(BadInput)
async def _value(_: Request, e: BadInput):
    return JSONX({"detail": str(e)}, status_code=422)


@app.on_event("startup")
def _startup():
    init_db()


from app.routers import auth, bid, business, core, forecast, sections, workspace, xray  # noqa: E402

for r in (core.router, auth.router, xray.router, sections.router, workspace.router, forecast.router, bid.router, business.router):
    app.include_router(r)
