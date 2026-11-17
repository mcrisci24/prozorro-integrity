from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import HTMLResponse, PlainTextResponse

from app.data.sources import IND_SQL
from app.deps import Ctx, ctx, metered
from app.services import report
from app.services import xray as svc

router = APIRouter(prefix="/api/v1/xray", tags=["tender x-ray"])


@router.get("/queue")
def queue(days: int = Query(60, ge=7, le=365), industry: str = Query("all"), c: Ctx = Depends(ctx)):
    if industry != "all" and industry not in IND_SQL:
        raise HTTPException(422, f"industry must be 'all' or one of {sorted(IND_SQL)}")
    return svc.queue(days, industry, c.viewer)


@router.get("/{tid}")
def xray(tid: str, c: Ctx = Depends(metered("xray"))):
    out = svc.xray(tid, c.viewer)
    if out is None:
        raise HTTPException(404, "this tender is not in the competitive-lot data (it may have no bids, or not be refreshed yet)")
    return out


@router.get("/{tid}/report")
def export(tid: str, fmt: str = Query("html", pattern="^(html|md)$"), lang: str = Query("en", pattern="^(en|uk)$"),
           c: Ctx = Depends(metered("export"))):
    if not c.plan["exports"]:
        raise HTTPException(403, f"evidence exports are not included in the {c.plan['name']} plan")
    out = svc.xray(tid, c.viewer)
    if out is None:
        raise HTTPException(404, "tender not found")
    md = report.xray_markdown(out, lang)
    if fmt == "md":
        return PlainTextResponse(md, media_type="text/markdown; charset=utf-8",
                                 headers={"Content-Disposition": f'attachment; filename="xray_{out["tender"]["tid"]}.md"'})
    return HTMLResponse(report.to_html(md, f"Tender X-ray {out['tender']['tid']}"),
                        headers={"Content-Disposition": f'attachment; filename="xray_{out["tender"]["tid"]}.html"'})
