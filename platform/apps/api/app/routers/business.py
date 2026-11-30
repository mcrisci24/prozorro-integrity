"""For business endpoints: counterparty check, bid or no bid, due diligence. Reasons to look, never verdicts."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query

from app.deps import Ctx, ctx, metered
from app.services import business as svc

router = APIRouter(prefix="/api/v1/business", tags=["for business"])


def _run(fn, *a):
    try:
        return fn(*a)
    except ValueError as e:
        raise HTTPException(422, str(e))


@router.get("/counterparty/{code}")
def get_counterparty(code: str, c: Ctx = Depends(ctx)):
    """Could this company's public-contract revenue collapse next year? Risk band, back-test, signals."""
    return _run(svc.counterparty, code)


@router.get("/newcomer")
def get_newcomer(buyer: str = Query(..., pattern=r"^\d{8}$"), c: Ctx = Depends(ctx)):
    """Bid or no bid: how often the cheapest newcomer lost at this buyer compared with Ukraine overall."""
    return _run(svc.newcomer, buyer)


@router.get("/due-diligence/{code}")
def get_due_diligence(code: str, c: Ctx = Depends(metered("due_diligence"))):
    return _run(svc.due_diligence, code)
