"""Sanction forecast endpoints. Probabilities of AMCU enforcement action, never of guilt (rule 1)."""
from __future__ import annotations

from fastapi import APIRouter, Body, Depends, HTTPException, Query

from app.deps import Ctx, ctx, metered, require
from app.services import forecast as svc

router = APIRouter(prefix="/api/v1/forecast", tags=["sanction forecast"])


@router.get("/status")
def get_status(c: Ctx = Depends(ctx)):
    """Model version, validation result, data dates. Always available, also when the model failed validation."""
    return svc.status()


@router.get("/search")
def get_search(q: str = Query(..., min_length=2, max_length=200), c: Ctx = Depends(ctx)):
    try:
        return svc.search(q, c.viewer)
    except svc.NotValidated as e:
        raise HTTPException(409, str(e))


@router.get("/company/{code}")
def get_company(code: str, c: Ctx = Depends(metered("forecast"))):
    if not code.isdigit() or len(code) not in (8, 10):
        raise HTTPException(422, "an EDRPOU code has 8 digits (companies) or 10 (sole traders)")
    out = svc.company(code, c.viewer)
    if out is None:
        raise HTTPException(404, "no forecast for this code: it had no lot bid in the 12 months before the prediction date")
    return out


@router.post("/company/{code}/scenario")
def post_scenario(code: str, changes: dict = Body(..., embed=True), c: Ctx = Depends(require("analyst")),
                  _m: Ctx = Depends(metered("forecast_scenario"))):
    """Analysts and above only, logged and rate-limited per organization (metered usage events): how the estimate
    moves when selected inputs change. An association in past data, not cause, and not guidance on avoiding scrutiny."""
    try:
        out = svc.scenario(code, changes, c.viewer)
    except svc.NotValidated as e:
        raise HTTPException(409, str(e))
    except ValueError as e:
        raise HTTPException(422, str(e))
    if out is None:
        raise HTTPException(404, "no forecast for this code")
    return out
