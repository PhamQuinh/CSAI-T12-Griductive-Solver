"""Entailment queries over PublicState only; no imports from griductive.game."""

from dataclasses import dataclass
from griductive.core.models import PublicState, Verdict


@dataclass(frozen=True)
class Classification:
    consistent: bool
    # Empty when KB is inconsistent; otherwise includes every unresolved cell.
    verdicts: tuple[tuple[str, Verdict], ...]


class LogicAgent:
    def classify(self, state: PublicState) -> Classification:
        """Check KB consistency first, then test both polarities for each unresolved cell."""
        raise NotImplementedError("Implement entailment classification")

    def next_move(self, state: PublicState) -> tuple[str, Verdict] | None:
        """Choose the first forced cell in row-major order; never guess."""
        raise NotImplementedError("Select a forced verdict, or report stuck/inconsistent")
