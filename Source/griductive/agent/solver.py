"""Entailment queries over PublicState only; no imports from griductive.game."""

from dataclasses import dataclass
from enum import Enum
from griductive.core.models import PublicState, Verdict
from .trace import SatQuery


@dataclass(frozen=True)
class Classification:
    consistent: bool
    # Empty when KB is inconsistent; otherwise includes every unresolved cell.
    verdicts: tuple[tuple[str, Verdict], ...]
    # Preserve actual queries for trace/metrics instead of rerunning the solver.
    queries: tuple[SatQuery, ...] = ()


class MoveStatus(str, Enum):
    FORCED = "FORCED"
    SOLVED = "SOLVED"
    STUCK = "STUCK"
    INCONSISTENT = "INCONSISTENT"


@dataclass(frozen=True)
class MoveDecision:
    # Only FORCED carries a cell and a CRIMINAL/INNOCENT verdict.
    status: MoveStatus
    cell: str | None = None
    verdict: Verdict | None = None
    queries: tuple[SatQuery, ...] = ()


class LogicAgent:
    def classify(self, state: PublicState) -> Classification:
        """Check KB consistency first, then test both polarities for each unresolved cell."""
        raise NotImplementedError("Implement entailment classification")

    def next_move(self, state: PublicState) -> MoveDecision:
        """Choose a forced verdict, or explicitly distinguish each terminal state."""
        raise NotImplementedError("Classify and return FORCED/SOLVED/STUCK/INCONSISTENT")
