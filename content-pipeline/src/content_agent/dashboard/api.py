"""FastAPI dashboard for the content pipeline.

Design notes:

- `Pipeline.start/resume/approve` all block until the pipeline hits a
  human-approval gate, fails, or completes -- that can be a long-running
  LLM call chain. We never run them on the request-handling coroutine;
  every mutating action is submitted to a small thread pool and the
  endpoint returns immediately. The frontend polls `GET /api/runs/{id}`
  (which just reads the checkpoint file) to reflect progress.
- One run at a time in flight per run_id: `_locks` prevents a second
  approve/reject/resume from racing the checkpoint file while a
  background thread still owns it.
- No new persistence layer -- this reads/writes exactly the same
  `runs/<run_id>.json` checkpoints the CLI already uses, so the CLI and
  dashboard can be used interchangeably on the same run.
"""

from __future__ import annotations

import asyncio
import threading
import uuid
from concurrent.futures import ThreadPoolExecutor
from typing import Optional

import httpx
from fastapi import APIRouter, Depends, FastAPI, HTTPException, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, ValidationError

from loguru import logger

from content_agent import auth
from content_agent.config import get_settings
from content_agent.dashboard.docx_export import export_run_to_docx, suggested_filename
from content_agent.models import ContentBrief, RunState, RunStatus, StageLog
from content_agent.pipeline_factory import build_pipeline
from content_agent.utils import new_run_id

app = FastAPI(title="Content Agent Dashboard API")

app.add_middleware(
    CORSMiddleware,
    # allow_credentials=True is required for the session cookie to be sent
    # cross-origin -- this only works with an explicit origin list, never
    # with "*". Add the real staging URL here once it exists (e.g.
    # "https://your-staging-domain.example") or the cookie won't be sent
    # and every request will look logged-out from that origin.
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

pipeline = build_pipeline()
_executor = ThreadPoolExecutor(max_workers=4, thread_name_prefix="pipeline-run")
_locks: dict[str, threading.Lock] = {}
_locks_guard = threading.Lock()


def _lock_for(run_id: str) -> threading.Lock:
    with _locks_guard:
        return _locks.setdefault(run_id, threading.Lock())


def _run_locked(run_id: str, fn, *args) -> None:
    lock = _lock_for(run_id)
    if not lock.acquire(blocking=False):
        return  # an action is already in flight for this run; ignore duplicate triggers
    try:
        fn(*args)
    except Exception as exc:  # noqa: BLE001 - this is the top of a background thread;
        # ThreadPoolExecutor.submit()'s Future is never awaited (fire-and-forget
        # by design, see module docstring below), so anything that escapes here
        # without being caught vanishes silently -- no log line, no failed
        # status, nothing. That is exactly what left runs stuck at "running"
        # forever with a fully-advanced progress bar and no visible error.
        # Whatever the underlying cause (a serialization error on the final
        # checkpoint write, the server restarting mid-flight under
        # `--reload`, etc.), it must always end in a visible, retryable
        # FAILED state instead of a silent ghost.
        logger.exception("Run {}: background action crashed outside stage handling", run_id)
        try:
            state = pipeline.checkpoints.load(run_id)
            state.status = RunStatus.FAILED
            state.history.append(
                StageLog(stage="background_task", status="failed", error=f"{type(exc).__name__}: {exc}")
            )
            pipeline.checkpoints.save(state)
        except Exception:
            logger.exception("Run {}: could not even persist the failure -- checkpoint may be corrupt", run_id)
    finally:
        lock.release()


# ---------------------------------------------------------------------------
# Site-audit proxy (separate SEO Audit & Competitor Intelligence platform)
# ---------------------------------------------------------------------------
# That platform's own `POST /audits/batch` blocks until every site in the
# batch has been crawled + analyzed (can be slow -- crawling is not fast).
# This dashboard's convention is "return immediately, poll for progress"
# (same as run creation above), so we wrap it in a fire-and-forget asyncio
# task and hand the caller a job_id to poll instead of making them wait on
# the request. This is a fully separate, in-memory feature -- it does not
# touch RunState/checkpoints, and jobs are lost on server restart (fine:
# results also live in the SEO service's own SQLite storage permanently,
# this is just a progress token for the UI).

_site_audit_jobs: dict[str, dict] = {}
_site_audit_jobs_guard = threading.Lock()


class SiteAuditRequest(BaseModel):
    urls: list[str]
    primary_url: Optional[str] = None
    labels: Optional[dict[str, str]] = None
    batch_label: Optional[str] = None


class SiteAuditJobSummary(BaseModel):
    job_id: str
    status: str  # "running" | "done" | "error"
    error: Optional[str] = None
    result: Optional[dict] = None
    # Base URL of the SEO service, so the frontend can resolve the
    # relative html/pdf/json links inside `result` (those files are
    # served by the SEO service itself, not this dashboard).
    service_base_url: Optional[str] = None


async def _run_site_audit(job_id: str, req: SiteAuditRequest) -> None:
    settings = get_settings()
    payload = req.model_dump(exclude_none=True)
    try:
        async with httpx.AsyncClient(timeout=300.0) as client:
            resp = await client.post(
                f"{settings.seo_audit_service_url}/audits/batch", json=payload
            )
            resp.raise_for_status()
            result = resp.json()
        with _site_audit_jobs_guard:
            _site_audit_jobs[job_id] = {"status": "done", "error": None, "result": result}
    except httpx.HTTPStatusError as e:
        detail = e.response.text[:500]
        with _site_audit_jobs_guard:
            _site_audit_jobs[job_id] = {
                "status": "error",
                "error": f"SEO service returned {e.response.status_code}: {detail}",
                "result": None,
            }
    except httpx.RequestError as e:
        with _site_audit_jobs_guard:
            _site_audit_jobs[job_id] = {
                "status": "error",
                "error": f"Could not reach SEO audit service at "
                f"{settings.seo_audit_service_url}: {e}",
                "result": None,
            }
    except Exception as e:
        with _site_audit_jobs_guard:
            _site_audit_jobs[job_id] = {"status": "error", "error": str(e), "result": None}


# ---------------------------------------------------------------------------
# Auth
# ---------------------------------------------------------------------------
# Login/logout/me are the only public endpoints on this app. Every other
# route below is registered on `protected` instead of `app` directly, via
# a router-level dependency -- so a new route added later is locked out by
# default unless someone deliberately puts it on `app` instead, rather than
# being open by default unless someone remembers to add a check.

protected = APIRouter(dependencies=[Depends(auth.get_current_user)])


class LoginRequest(BaseModel):
    username: str
    password: str


class UserOut(BaseModel):
    username: str
    role: str


@app.post("/api/auth/login", response_model=UserOut)
def login(req: LoginRequest, request: Request, response: Response):
    auth.check_rate_limit(request, req.username)
    user = auth.verify_credentials(req.username, req.password)
    if user is None:
        auth.record_failed_attempt(request, req.username)
        raise HTTPException(401, "Invalid username or password.")
    auth.clear_failed_attempts(request, req.username)

    settings = get_settings()
    token = auth.create_session_token(user["username"], user["role"])
    response.set_cookie(
        key="session",
        value=token,
        httponly=True,
        secure=settings.session_cookie_secure,
        samesite="lax",
        max_age=settings.session_max_age_minutes * 60,
        path="/",
    )
    return UserOut(**user)


@app.post("/api/auth/logout")
def logout(response: Response):
    response.delete_cookie("session", path="/")
    return {"ok": True}


@app.get("/api/auth/me", response_model=UserOut)
def me(user: dict = Depends(auth.get_current_user)):
    return UserOut(**user)





class NewRunRequest(BaseModel):
    topic: str
    target_keyword: str
    page_type: str
    target_country: str
    language: str = "es"
    business_goal: Optional[str] = None
    target_audience: Optional[str] = None
    content_format: str = "unstructured"
    origin_iata: Optional[str] = None
    destination_iata: Optional[str] = None


class DecisionRequest(BaseModel):
    notes: Optional[str] = None


class RunSummary(BaseModel):
    run_id: str
    status: str
    topic: str
    page_type: str
    current_stage: Optional[str] = None
    current_stage_index: int
    total_stages: int
    updated_at: str


def _summarize(state: RunState) -> RunSummary:
    current_stage = None
    if 0 <= state.current_stage_index < len(pipeline.stages):
        current_stage = pipeline.stages[state.current_stage_index].name
    return RunSummary(
        run_id=state.run_id,
        status=state.status.value,
        topic=state.brief.topic,
        page_type=state.brief.page_type,
        current_stage=current_stage,
        current_stage_index=state.current_stage_index,
        total_stages=len(pipeline.stages),
        updated_at=state.updated_at.isoformat(),
    )


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------


@protected.get("/api/runs", response_model=list[RunSummary])
def list_runs():
    summaries = []
    for run_id in pipeline.checkpoints.list_run_ids():
        try:
            summaries.append(_summarize(pipeline.load_reconciled(run_id)))
        except Exception:
            continue  # skip unreadable/corrupt checkpoints rather than 500ing the whole list
    summaries.sort(key=lambda s: s.updated_at, reverse=True)
    return summaries


@protected.post("/api/runs", response_model=RunSummary, status_code=201)
def create_run(req: NewRunRequest):
    try:
        brief = ContentBrief(
            topic=req.topic,
            target_keyword=req.target_keyword,
            page_type=req.page_type,
            target_country=req.target_country,
            language=req.language,
            business_goal=req.business_goal,
            target_audience=req.target_audience,
            content_format=req.content_format,
            origin_iata=req.origin_iata,
            destination_iata=req.destination_iata,
        )
    except ValidationError as exc:
        # ContentBrief is built here from a plain dict, not parsed directly
        # from the request body -- so FastAPI's automatic request-validation
        # handling never sees this. Left uncaught, a pydantic.ValidationError
        # is not an HTTPException, so it falls through to a bare 500 with no
        # detail (confirmed: this is exactly what produced the "Internal
        # Server Error" a malformed origin_iata/destination_iata, e.g. a
        # 2-letter code, triggered in the dashboard). Convert it to a 422
        # with the actual field-level message instead.
        messages = [
            f"{'.'.join(str(p) for p in err['loc'])}: {err['msg']}" for err in exc.errors()
        ]
        raise HTTPException(422, detail="; ".join(messages))

    run_id = new_run_id()
    # Write the initial PENDING state synchronously so it shows up in the
    # list immediately, then hand the actual (slow) run to the pool.
    initial = RunState(run_id=run_id, brief=brief)
    pipeline.checkpoints.save(initial)
    _executor.submit(_run_locked, run_id, pipeline.resume, run_id)
    return _summarize(initial)


@protected.get("/api/runs/{run_id}")
def get_run(run_id: str):
    try:
        state = pipeline.load_reconciled(run_id)
    except FileNotFoundError:
        raise HTTPException(404, f"No run found with id {run_id!r}")
    return state.model_dump(mode="json")


@protected.post("/api/runs/{run_id}/approve", response_model=RunSummary)
def approve_run(run_id: str, req: DecisionRequest):
    state = _require_state(run_id)
    if state.status != RunStatus.AWAITING_APPROVAL:
        raise HTTPException(409, f"Run is not awaiting approval (status={state.status.value})")
    _executor.submit(_run_locked, run_id, pipeline.approve, run_id, req.notes)
    return _summarize(state)


@protected.post("/api/runs/{run_id}/reject", response_model=RunSummary)
def reject_run(run_id: str, req: DecisionRequest):
    state = _require_state(run_id)
    if state.status != RunStatus.AWAITING_APPROVAL:
        raise HTTPException(409, f"Run is not awaiting approval (status={state.status.value})")
    result = pipeline.reject(run_id, notes=req.notes)  # fast, synchronous, no LLM calls
    return _summarize(result)


@protected.post("/api/runs/{run_id}/resume", response_model=RunSummary)
def resume_run(run_id: str):
    state = _require_state(run_id)
    if state.status not in (RunStatus.FAILED,):
        raise HTTPException(409, f"Run is not in a resumable state (status={state.status.value})")
    _executor.submit(_run_locked, run_id, pipeline.resume, run_id)
    return _summarize(state)


@protected.get("/api/runs/{run_id}/docx")
def download_docx(run_id: str):
    state = _require_state(run_id)
    buffer = export_run_to_docx(state)
    if buffer is None:
        raise HTTPException(409, "This run hasn't produced a draft yet")
    filename = suggested_filename(state)
    return StreamingResponse(
        buffer,
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@protected.post("/api/site-audits", response_model=SiteAuditJobSummary, status_code=202)
async def create_site_audit(req: SiteAuditRequest):
    if req.primary_url and req.primary_url not in req.urls:
        raise HTTPException(400, "primary_url must be one of the URLs in 'urls'.")
    job_id = str(uuid.uuid4())
    with _site_audit_jobs_guard:
        _site_audit_jobs[job_id] = {"status": "running", "error": None, "result": None}
    asyncio.create_task(_run_site_audit(job_id, req))
    return SiteAuditJobSummary(job_id=job_id, status="running")


@protected.get("/api/site-audits/{job_id}", response_model=SiteAuditJobSummary)
def get_site_audit(job_id: str):
    with _site_audit_jobs_guard:
        job = _site_audit_jobs.get(job_id)
    if job is None:
        raise HTTPException(404, f"No site-audit job with id {job_id!r}")
    settings = get_settings()
    return SiteAuditJobSummary(job_id=job_id, service_base_url=settings.seo_audit_service_url, **job)


def _require_state(run_id: str) -> RunState:
    try:
        return pipeline.load_reconciled(run_id)
    except FileNotFoundError:
        raise HTTPException(404, f"No run found with id {run_id!r}")


app.include_router(protected)