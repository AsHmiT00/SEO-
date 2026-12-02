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

import threading
from concurrent.futures import ThreadPoolExecutor
from typing import Optional

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from content_agent.dashboard.docx_export import export_run_to_docx, suggested_filename
from content_agent.models import ContentBrief, RunState, RunStatus
from content_agent.pipeline_factory import build_pipeline
from content_agent.utils import new_run_id

app = FastAPI(title="Content Agent Dashboard API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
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
    finally:
        lock.release()


# ---------------------------------------------------------------------------
# Request/response shapes
# ---------------------------------------------------------------------------


class NewRunRequest(BaseModel):
    topic: str
    target_keyword: str
    page_type: str
    target_country: str
    language: str = "es"
    business_goal: Optional[str] = None
    target_audience: Optional[str] = None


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


@app.get("/api/runs", response_model=list[RunSummary])
def list_runs():
    summaries = []
    for run_id in pipeline.checkpoints.list_run_ids():
        try:
            summaries.append(_summarize(pipeline.checkpoints.load(run_id)))
        except Exception:
            continue  # skip unreadable/corrupt checkpoints rather than 500ing the whole list
    summaries.sort(key=lambda s: s.updated_at, reverse=True)
    return summaries


@app.post("/api/runs", response_model=RunSummary, status_code=201)
def create_run(req: NewRunRequest):
    brief = ContentBrief(
        topic=req.topic,
        target_keyword=req.target_keyword,
        page_type=req.page_type,
        target_country=req.target_country,
        language=req.language,
        business_goal=req.business_goal,
        target_audience=req.target_audience,
    )
    run_id = new_run_id()
    # Write the initial PENDING state synchronously so it shows up in the
    # list immediately, then hand the actual (slow) run to the pool.
    initial = RunState(run_id=run_id, brief=brief)
    pipeline.checkpoints.save(initial)
    _executor.submit(_run_locked, run_id, pipeline.start, brief, run_id)
    return _summarize(initial)


@app.get("/api/runs/{run_id}")
def get_run(run_id: str):
    try:
        state = pipeline.checkpoints.load(run_id)
    except FileNotFoundError:
        raise HTTPException(404, f"No run found with id {run_id!r}")
    return state.model_dump(mode="json")


@app.post("/api/runs/{run_id}/approve", response_model=RunSummary)
def approve_run(run_id: str, req: DecisionRequest):
    state = _require_state(run_id)
    if state.status != RunStatus.AWAITING_APPROVAL:
        raise HTTPException(409, f"Run is not awaiting approval (status={state.status.value})")
    _executor.submit(_run_locked, run_id, pipeline.approve, run_id, req.notes)
    return _summarize(state)


@app.post("/api/runs/{run_id}/reject", response_model=RunSummary)
def reject_run(run_id: str, req: DecisionRequest):
    state = _require_state(run_id)
    if state.status != RunStatus.AWAITING_APPROVAL:
        raise HTTPException(409, f"Run is not awaiting approval (status={state.status.value})")
    result = pipeline.reject(run_id, notes=req.notes)  # fast, synchronous, no LLM calls
    return _summarize(result)


@app.post("/api/runs/{run_id}/resume", response_model=RunSummary)
def resume_run(run_id: str):
    state = _require_state(run_id)
    if state.status not in (RunStatus.FAILED,):
        raise HTTPException(409, f"Run is not in a resumable state (status={state.status.value})")
    _executor.submit(_run_locked, run_id, pipeline.resume, run_id)
    return _summarize(state)


@app.get("/api/runs/{run_id}/docx")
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


def _require_state(run_id: str) -> RunState:
    try:
        return pipeline.checkpoints.load(run_id)
    except FileNotFoundError:
        raise HTTPException(404, f"No run found with id {run_id!r}")
