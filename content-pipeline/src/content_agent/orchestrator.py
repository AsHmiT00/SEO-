"""The pipeline runner.

Core guarantees this module provides:

1. **Checkpoint after every stage.** State is written to disk the moment a
   stage succeeds, before the next stage starts.
2. **Resume from the last good checkpoint, not from the start.** If stage N
   fails, `current_stage_index` still points at N (it's only advanced on
   success), so calling `resume()` retries exactly the failed stage with
   every prior stage's output intact -- nothing is redone.
3. **Human approval gates actually pause execution.** Hitting a
   `HumanApprovalStage` stops the pipeline and persists
   `status=AWAITING_APPROVAL`. Nothing past that point runs until a human
   calls `approve()` (or the run is `reject()`-ed, which halts it for good
   until someone edits the checkpoint or starts a fresh run).
"""

from __future__ import annotations

from pathlib import Path
from typing import List, Optional

from loguru import logger

from content_agent.checkpoint import CheckpointStore
from content_agent.models import ApprovalRecord, ContentBrief, RunState, RunStatus, StageLog
from content_agent.stages.base import Dependencies, HumanApprovalStage, Stage
from content_agent.utils import new_run_id


class Pipeline:
    def __init__(self, stages: List[Stage], deps: Dependencies, checkpoint_dir: Path | str):
        if not stages:
            raise ValueError("Pipeline requires at least one stage")
        self.stages = stages
        self.deps = deps
        self.checkpoints = CheckpointStore(checkpoint_dir)

    # -- entry points ----------------------------------------------------

    def start(self, brief: ContentBrief, run_id: Optional[str] = None) -> RunState:
        run_id = run_id or new_run_id()
        if self.checkpoints.exists(run_id):
            raise ValueError(f"run_id {run_id!r} already exists -- use resume() instead")
        state = RunState(run_id=run_id, brief=brief)
        self.checkpoints.save(state)
        return self._advance(state)

    def resume(self, run_id: str) -> RunState:
        state = self.checkpoints.load(run_id)
        if state.status == RunStatus.REJECTED:
            raise ValueError(f"Run {run_id} was rejected and cannot be resumed automatically.")
        if state.status == RunStatus.COMPLETED:
            logger.info("Run {} is already completed.", run_id)
            return state
        return self._advance(state)

    def approve(self, run_id: str, notes: Optional[str] = None) -> RunState:
        state = self.checkpoints.load(run_id)
        if state.status != RunStatus.AWAITING_APPROVAL:
            raise ValueError(
                f"Run {run_id} is not awaiting approval (status={state.status.value})."
            )
        gate = self.stages[state.current_stage_index]
        state.approvals[gate.name] = ApprovalRecord(stage=gate.name, decision="approved", notes=notes)
        state.current_stage_index += 1
        state.status = RunStatus.RUNNING
        self.checkpoints.save(state)
        logger.info("Run {}: approved gate '{}'.", run_id, gate.name)
        return self._advance(state)

    def reject(self, run_id: str, notes: Optional[str] = None) -> RunState:
        state = self.checkpoints.load(run_id)
        if state.status != RunStatus.AWAITING_APPROVAL:
            raise ValueError(
                f"Run {run_id} is not awaiting approval (status={state.status.value})."
            )
        gate = self.stages[state.current_stage_index]
        state.approvals[gate.name] = ApprovalRecord(stage=gate.name, decision="rejected", notes=notes)
        state.status = RunStatus.REJECTED
        self.checkpoints.save(state)
        logger.info("Run {}: rejected at gate '{}'.", run_id, gate.name)
        return state

    # -- internals ---------------------------------------------------------

    def reconcile(self, state: RunState) -> RunState:
        """Self-heals one specific stuck state: every stage's `state.history`
        entry says "success" and `current_stage_index` has already reached
        the end of `self.stages`, but `status` never got flipped to
        COMPLETED. This happens if the process (background thread, or the
        whole server under `uvicorn --reload`) died in the narrow window
        between the last per-stage checkpoint save and the trailing
        `status = COMPLETED` write at the bottom of `_advance` -- the run
        genuinely finished, but the final "it's done" flag never landed.

        Deliberately narrow: only corrects status when every stage that ran
        actually succeeded. A run stuck for any other reason (a stage that
        actually failed, still mid-flight, awaiting approval) is left alone
        -- this is a repair for one specific, provably-safe inconsistency,
        not a general "make status agree with progress" hammer.
        """
        already_terminal = state.status in (RunStatus.COMPLETED, RunStatus.FAILED, RunStatus.REJECTED)
        all_stages_done = state.current_stage_index >= len(self.stages)
        last_entry_ok = bool(state.history) and state.history[-1].status == "success"

        if not already_terminal and all_stages_done and last_entry_ok:
            logger.warning(
                "Run {}: found stuck at status={} with all {} stages already "
                "succeeded in history -- self-healing to COMPLETED.",
                state.run_id,
                state.status.value,
                len(self.stages),
            )
            state.status = RunStatus.COMPLETED
            self.checkpoints.save(state)

        return state

    def load_reconciled(self, run_id: str) -> RunState:
        """The read path the API should use everywhere instead of calling
        `checkpoints.load()` directly -- see `reconcile()`."""
        return self.reconcile(self.checkpoints.load(run_id))

    def _advance(self, state: RunState) -> RunState:
        state.status = RunStatus.RUNNING
        while state.current_stage_index < len(self.stages):
            stage = self.stages[state.current_stage_index]

            if isinstance(stage, HumanApprovalStage):
                state.status = RunStatus.AWAITING_APPROVAL
                self.checkpoints.save(state)
                logger.info(
                    "Run {}: paused for human approval at '{}' -- {}",
                    state.run_id,
                    stage.name,
                    stage.description,
                )
                return state

            logger.info("Run {}: running stage '{}'", state.run_id, stage.name)
            try:
                state = stage.run(state, self.deps)
            except Exception as exc:  # noqa: BLE001 - deliberately broad: any stage failure halts the run safely
                logger.exception("Run {}: stage '{}' failed", state.run_id, stage.name)
                state.status = RunStatus.FAILED
                state.history.append(StageLog(stage=stage.name, status="failed", error=str(exc)))
                self.checkpoints.save(state)
                return state

            state.history.append(StageLog(stage=stage.name, status="success"))
            state.current_stage_index += 1
            self.checkpoints.save(state)

        state.status = RunStatus.COMPLETED
        self.checkpoints.save(state)
        logger.info("Run {}: completed.", state.run_id)
        return state