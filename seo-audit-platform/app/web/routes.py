"""
Application Routes
"""

import asyncio

from typing import Dict, List, Optional

from fastapi import APIRouter
from fastapi import Request
from fastapi import HTTPException
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel, Field

from app.web.service import AuditService


router = APIRouter()

templates = Jinja2Templates(directory="templates")

service = AuditService()


# ==========================================
# Request Models
# ==========================================

class AuditRequest(BaseModel):
    url: str


class BatchAuditRequest(BaseModel):

    urls: List[str] = Field(..., min_length=1)

    # If provided, must be one of `urls`. Tags that site role="primary"
    # (e.g. "our site") vs role="competitor" for everything else.
    primary_url: Optional[str] = None

    # Optional friendly names per URL, e.g. {"https://a.com": "Us"}
    labels: Optional[Dict[str, str]] = None

    # Optional friendly name for the batch itself.
    batch_label: Optional[str] = None


# ==========================================
# Home Page
# ==========================================

@router.get("/", response_class=HTMLResponse)
async def home(request: Request):

    return templates.TemplateResponse(
        request=request,
        name="index.html",
        context={
            "title": "AI SEO Agent"
        }
    )


# ==========================================
# Single-URL Audit API
# ==========================================

@router.post("/audit")
async def audit(request: AuditRequest):

    try:

        report = await service.build_report(
            request.url
        )

        export = await asyncio.to_thread(
            service.export_report,
            report
        )

        return {

            "success": export.success,

            "audit_id": export.audit_id,

            "score": round(report.overall_score, 2),

            "grade": report.overall_grade,

            "html": "/" + export.html_path.replace("\\", "/"),

            "pdf": "/" + export.pdf_path.replace("\\", "/"),

            "json": "/" + export.json_path.replace("\\", "/")

        }

    except ValueError as e:

        # Crawl failed (site down, blocked, unreachable, etc.)
        raise HTTPException(status_code=422, detail=str(e))

    except Exception as e:

        raise HTTPException(
            status_code=500,
            detail=repr(e)
        )


# ==========================================
# Batch Audit API (our site + competitors)
# ==========================================

@router.post("/audits/batch")
async def audit_batch(request: BatchAuditRequest):

    if request.primary_url and request.primary_url not in request.urls:

        raise HTTPException(
            status_code=400,
            detail="primary_url must be one of the URLs in 'urls'."
        )

    try:

        batch = await service.build_batch(
            urls=request.urls,
            primary_url=request.primary_url,
            labels=request.labels,
            batch_label=request.batch_label,
        )

    except Exception as e:

        raise HTTPException(status_code=500, detail=repr(e))

    def _to_dict(outcome):

        payload = {
            "url": outcome.url,
            "role": outcome.role,
            "success": outcome.success,
        }

        if outcome.success:

            payload.update({
                "audit_id": outcome.audit_id,
                "score": outcome.score,
                "grade": outcome.grade,
                "html": "/" + outcome.html_path.replace("\\", "/"),
                "pdf": "/" + outcome.pdf_path.replace("\\", "/"),
                "json": "/" + outcome.json_path.replace("\\", "/"),
            })

        else:

            payload["error"] = outcome.error

        return payload

    return {
        "batch_id": batch.batch_id,
        "label": batch.label,
        "total": len(batch.results),
        "succeeded": sum(1 for r in batch.results if r.success),
        "failed": sum(1 for r in batch.results if not r.success),
        "results": [_to_dict(r) for r in batch.results],
    }


# ==========================================
# Read APIs: browsing past audits
# ==========================================

@router.get("/audits")
async def list_audits():

    rows = await asyncio.to_thread(service.storage.list_audits)

    return [dict(row) for row in rows]


@router.get("/audits/{audit_id}")
async def get_audit(audit_id: int):

    detail = await asyncio.to_thread(
        service.storage.get_audit_detail,
        audit_id
    )

    if detail is None:

        raise HTTPException(status_code=404, detail="Audit not found.")

    return detail


@router.get("/batches")
async def list_batches():

    rows = await asyncio.to_thread(service.storage.list_batches)

    return [dict(row) for row in rows]


@router.get("/audits/batch/{batch_id}")
async def get_batch(batch_id: int):

    batch_row = await asyncio.to_thread(
        service.storage.get_batch,
        batch_id
    )

    if batch_row is None:

        raise HTTPException(status_code=404, detail="Batch not found.")

    audit_rows = await asyncio.to_thread(
        service.storage.list_batch_audits,
        batch_id
    )

    return {
        "batch": dict(batch_row),
        "audits": [dict(row) for row in audit_rows],
    }
