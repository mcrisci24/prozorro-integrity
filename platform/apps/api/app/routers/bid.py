"""Bid pricing endpoints: the chance of winning a lot at each price, from public history, and the expected-profit-best
price for the caller's own cost. Estimates, not causal effects; expected profits are simulated."""
from __future__ import annotations

import datetime as dt
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from app.deps import Ctx, ctx, metered
from app.services import bid as svc

router = APIRouter(prefix="/api/v1/bid", tags=["bid pricing"])


class PriceRequest(BaseModel):
    firm: str = Field(..., pattern=r"^\d{8}$", description="the bidding company's EDRPOU")
    buyer: str = Field(..., pattern=r"^\d{8}$", description="the buyer's EDRPOU")
    cpv: str = Field(..., pattern=r"^\d{2}(\d{6}(-\d)?)?$", description="CPV code or its 2-digit division")
    method: Literal["priceQuotation", "aboveThreshold", "belowThreshold", "aboveThresholdUA", "aboveThresholdEU"]
    budget: float = Field(..., gt=0, description="the lot's budget, UAH")
    stage: Literal["final", "initial"] | None = Field(None, description="default: initial for auctions, final for price quotations")
    deadline: dt.date | None = Field(None, description="the lot's bid deadline (default today)")
    cost: float | None = Field(None, gt=0, description="the bidder's cost to deliver, UAH; without it there is no recommendation")
    prep_cost: float = Field(0.0, ge=0)
    min_margin: float | None = Field(None, ge=0, lt=1)
    min_p: float | None = Field(None, ge=0, lt=1)
    budget_includes_vat: bool | None = Field(None, description="the budget includes VAT")
    vat_payer: bool | None = Field(None, description="the bidder is a VAT payer (its price then carries 20% VAT)")


@router.get("/status")
def get_status(c: Ctx = Depends(ctx)):
    """Which price stages have a validated model, its gates and held-out results."""
    return svc.status()


@router.post("/price")
def post_price(body: PriceRequest, c: Ctx = Depends(metered("bid_price"))):
    dl = dt.datetime.combine(body.deadline, dt.time(18, 0)) if body.deadline else None
    try:
        return svc.price(body.firm, body.buyer, body.cpv[:2], body.method, body.budget, body.stage, body.cost,
                         body.prep_cost, body.min_margin, body.min_p, dl, body.budget_includes_vat, body.vat_payer)
    except svc.NotAvailable as e:
        raise HTTPException(409, str(e))
    except ValueError as e:
        raise HTTPException(422, str(e))
