"""Entailment queries over PublicState only; no imports from griductive.game."""

from dataclasses import dataclass
from enum import Enum
from typing import Protocol
from griductive.core.models import PublicState, Verdict
from .trace import QueryCaller, SatQuery


@dataclass(frozen=True)
class Classification:
    consistent: bool
    # Empty when KB is inconsistent; otherwise includes every unresolved cell.
    verdicts: tuple[tuple[str, Verdict], ...]
    # Preserve actual queries for trace/metrics instead of rerunning the solver.
    queries: tuple[SatQuery, ...] = ()


class PublicClassifier(Protocol):
    """Callable injected into Engine: public data in, classification/queries out.

    Engine must request a fresh classification with caller=ENGINE before any
    state mutation. It must not reuse the decision supplied by the GUI/Agent.
    """

    def __call__(
        self, state: PublicState, *, caller: QueryCaller = QueryCaller.AGENT
    ) -> Classification: ...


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
    def classify(
        self, state: PublicState, *, caller: QueryCaller = QueryCaller.AGENT
    ) -> Classification:
        """Check consistency, then both polarities for every unresolved cell.

        Label every query with caller. Use core.variables for IDs and ordering.
        On timeout, re-raise SolverTimeoutError carrying all queries from this
        invocation, including the timed-out query exactly once. Previous calls
        must not contaminate this invocation's query history.
        """
        raise NotImplementedError("Implement entailment classification")

    def next_move(self, state: PublicState) -> MoveDecision:
        """Choose a forced verdict, or explicitly distinguish each terminal state."""
        raise NotImplementedError("Classify and return FORCED/SOLVED/STUCK/INCONSISTENT")
