"""Shared errors; expected logical outcomes are returned as statuses instead."""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from griductive.sat.dpll import SolverStats


class PuzzleValidationError(ValueError):
    """Malformed puzzle/clue/region, including invalid references or parameters."""


class InvalidActionError(ValueError):
    """Invalid cell, UNKNOWN submission, or a verdict for an already revealed card."""


class SolverTimeoutError(TimeoutError):
    """A solve call expired; preserve its partial measurements, never imply UNSAT."""

    def __init__(self, stats: SolverStats) -> None:
        super().__init__("SAT solver exceeded its time limit")
        self.stats = stats
