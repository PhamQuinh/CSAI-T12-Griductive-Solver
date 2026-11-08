"""Shared errors; expected logical outcomes are returned as statuses instead."""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from griductive.agent.trace import SatQuery
    from griductive.sat.dpll import SolverStats


class PuzzleValidationError(ValueError):
    """Malformed puzzle/clue/region, including invalid references or parameters."""


class InvalidActionError(ValueError):
    """Invalid cell, UNKNOWN submission, or a verdict for an already revealed card."""


class SolverTimeoutError(TimeoutError):
    """A call expired; never imply UNSAT or a proved verdict.

    Solver creates the error with partial stats (queries defaults to empty).
    Agent adds operation-scoped query history, including the failing TIMEOUT
    record, before propagating. stats always describes ONLY the failing solve
    call, not the cumulative operation. Controller combines earlier phase
    queries itself, without appending that failing call a second time.
    """

    def __init__(
        self, stats: SolverStats, *, queries: tuple[SatQuery, ...] = ()
    ) -> None:
        super().__init__("SAT solver exceeded its time limit")
        self.stats = stats
        self.queries = queries
