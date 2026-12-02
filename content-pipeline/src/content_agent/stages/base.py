from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass

from content_agent.config import Settings
from content_agent.llm.base import LLMProvider
from content_agent.models import RunState
from content_agent.research.base import SearchAdapter


@dataclass
class Dependencies:
    """Everything a stage might need, bundled so the orchestrator only has
    to thread one object through instead of growing a parameter list every
    time a stage needs something new."""

    llm: LLMProvider
    search: SearchAdapter
    settings: Settings


class Stage(ABC):
    """One unit of pipeline work. A stage must be safe to re-run from
    scratch: it should only read fields already present on `state` and
    only write its own output field(s), never partially mutate state before
    it has a fully validated result in hand."""

    name: str

    @abstractmethod
    def run(self, state: RunState, deps: Dependencies) -> RunState:
        ...


class HumanApprovalStage(Stage):
    """A named gate where a human must explicitly approve before the
    pipeline continues. The orchestrator intercepts this stage type before
    ever calling `.run()` -- it exists purely as a marker with a name and a
    human-readable description of what's being reviewed."""

    def __init__(self, name: str, description: str):
        self.name = name
        self.description = description

    def run(self, state: RunState, deps: Dependencies) -> RunState:  # pragma: no cover
        # Never actually invoked: the orchestrator pauses on this stage type
        # before calling run(). Kept only to satisfy the Stage interface.
        return state
