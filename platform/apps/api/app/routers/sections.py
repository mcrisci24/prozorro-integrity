"""One documented endpoint per dashboard section. Route handlers only validate and delegate."""
from __future__ import annotations

import re

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from app.config import settings
from app.data.sources import IND_SQL
from app.deps import Ctx, ctx, metered, require
from app.services import (
    amcu,
    dasu,
    favouritism,
    investigations,
    linked,
    models,
    overview,
    priority,
    quiet,
    registers,
    subcontracting,
)

router = APIRouter(prefix="/api/v1")


def _industry(industry: str) -> str:
    if industry != "all" and industry not in IND_SQL:
        raise HTTPException(422, f"industry must be 'all' or one of {sorted(IND_SQL)}")
    return industry


def _code(code: str) -> str:
    if not re.fullmatch(r"\d{8}|\d{10}", code):
        raise HTTPException(422, "an 8-digit EDRPOU or 10-digit RNOKPP is required")
    return code


@router.get("/overview", tags=["0 overview"])
def get_overview(c: Ctx = Depends(ctx)):
    return overview.overview(c.viewer)


@router.get("/linked-bidders", tags=["1 linked bidders"])
def get_linked(days: int = Query(180), industry: str = Query("all"), c: Ctx = Depends(ctx)):
    if days not in (30, 60, 90, 180, 365, 730):
        raise HTTPException(422, "days must be one of 30, 60, 90, 180, 365, 730")
    return linked.linked(days, _industry(industry), c.viewer)


@router.get("/amcu/check", tags=["2 amcu"])
def get_amcu(codes: str = Query("", max_length=4000), c: Ctx = Depends(ctx)):
    return amcu.check(codes, c.viewer)


@router.get("/amcu/sanction-effect", tags=["2 amcu"])
def get_sanction_effect(c: Ctx = Depends(ctx)):
    return amcu.sanction_effect()


@router.get("/amcu/successors", tags=["2 amcu"])
def get_successors(q: str = Query("", max_length=200), c: Ctx = Depends(ctx)):
    return amcu.successor_list(q, c.viewer)


@router.get("/quiet-markets", tags=["3 quiet markets"])
def get_quiet(min_shared: int = Query(5, ge=3, le=30), c: Ctx = Depends(ctx)):
    return quiet.quiet(min_shared, c.viewer)


@router.get("/dasu/coding-series", tags=["4 dasu codes"])
def get_series(c: Ctx = Depends(ctx)):
    return {"series": dasu.coding_series(), "sample": dasu.SAMPLE}


class SuggestBody(BaseModel):
    text: str = Field(min_length=1, max_length=20000)


@router.post("/dasu/suggest", tags=["4 dasu codes"])
def post_suggest(body: SuggestBody, c: Ctx = Depends(ctx)):
    return dasu.suggest(body.text)


@router.get("/dasu/backlog", tags=["4 dasu codes"])
def get_backlog(c: Ctx = Depends(ctx)):
    return {"rows": dasu.backlog_size()}


@router.post("/dasu/batch", tags=["4 dasu codes"])
async def post_batch(file: UploadFile | None = File(None), text_col: str | None = Form(None),
                     c: Ctx = Depends(require("analyst"))):
    data = await file.read() if file is not None else None
    if data is not None and len(data) > 50 * 1024 * 1024:
        raise HTTPException(413, "upload limit is 50 MB")
    return dasu.start_batch(c.org.id, data, text_col)


@router.get("/dasu/batch/{job_id}", tags=["4 dasu codes"])
def get_job(job_id: str, c: Ctx = Depends(ctx)):
    j = dasu.job(job_id, c.org.id)
    if not j:
        raise HTTPException(404, "no such job")
    return j


@router.get("/dasu/batch/{job_id}/download", tags=["4 dasu codes"])
def get_job_file(job_id: str, c: Ctx = Depends(ctx)):
    j = dasu.job(job_id, c.org.id)
    if not j or j.get("status") != "done":
        raise HTTPException(404, "job not finished")
    if not c.plan["exports"]:
        raise HTTPException(403, f"exports are not included in the {c.plan['name']} plan")
    return FileResponse(settings().var / "jobs" / f"{job_id}.csv", media_type="text/csv", filename="dasu_suggested_codes.csv")


@router.get("/registers/lookup", tags=["5 registers"])
def get_registers(q: str = Query(..., min_length=3, max_length=200), c: Ctx = Depends(metered("register_lookup"))):
    try:
        return registers.lookup(q, c.viewer)
    except PermissionError as e:
        raise HTTPException(403, str(e)) from e


@router.get("/favouritism", tags=["6 favouritism"])
def get_fav(level: str = Query("officer", pattern="^(officer|buyer)$"), q: str = Query("", max_length=200),
            c: Ctx = Depends(ctx)):
    return favouritism.favouritism(level, q, c.viewer)


@router.get("/favouritism/buyer-side", tags=["6 favouritism"])
def get_buyer_side(c: Ctx = Depends(ctx)):
    return favouritism.BUYER_SIDE


@router.get("/subcontracting", tags=["7 subcontracting"])
def get_sub(c: Ctx = Depends(ctx)):
    return subcontracting.subcontracting(c.viewer)


@router.get("/review-priority", tags=["8 review priority"])
def get_priority(min_ties: int = Query(2, ge=1, le=4), q: str = Query("", max_length=100), limit: int = Query(1000, le=5000),
                 c: Ctx = Depends(ctx)):
    return priority.priority(min_ties, c.viewer, limit, q)


@router.get("/models", tags=["9 model performance"])
def get_models(c: Ctx = Depends(ctx)):
    return models.cards()


@router.get("/models/{key}", tags=["9 model performance"])
def get_model(key: str, c: Ctx = Depends(ctx)):
    d = models.detail(key)
    if not d:
        raise HTTPException(404, "no such model")
    return d


@router.get("/company/{code}", tags=["investigations"])
def get_company(code: str, c: Ctx = Depends(metered("company"))):
    return investigations.company(_code(code), c.viewer)


@router.get("/buyer/{code}", tags=["investigations"])
def get_buyer(code: str, c: Ctx = Depends(metered("buyer"))):
    if not re.fullmatch(r"\d{8}", code):
        raise HTTPException(422, "a buyer is identified by an 8-digit EDRPOU")
    return investigations.buyer(code, c.viewer)


@router.get("/pair/{a}/{b}", tags=["investigations"])
def get_pair(a: str, b: str, c: Ctx = Depends(metered("pair"))):
    return investigations.pair(_code(a), _code(b), c.viewer)
