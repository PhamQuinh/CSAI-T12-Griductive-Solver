"""Version 1 trace contract and JSON export of public information only."""

import json
from dataclasses import asdict, dataclass, field
from enum import Enum
from pathlib import Path

from griductive.core.models import Clue, PublicState, Verdict
from griductive.logic.cnf import Literal
from griductive.sat.dpll import SolverStats


class QueryCaller(str, Enum):
    AGENT = "AGENT"
    ENGINE = "ENGINE"


class QueryOutcome(str, Enum):
    SAT = "SAT"
    UNSAT = "UNSAT"
    TIMEOUT = "TIMEOUT"


class RunOutcome(str, Enum):
    SOLVED = "SOLVED"
    STUCK = "STUCK"
    INCONSISTENT = "INCONSISTENT"
    TIMEOUT = "TIMEOUT"
    ERROR = "ERROR"


@dataclass(frozen=True)
class SatQuery:
    caller: QueryCaller
    # Empty for a consistency query; tuple supports future multi-literal calls.
    assumptions: tuple[Literal, ...]
    outcome: QueryOutcome
    stats: SolverStats


@dataclass(frozen=True)
class DeductionStep:
    step: int
    active_clue_ids: tuple[str, ...]
    queries: tuple[SatQuery, ...]
    cell: str
    verdict: Verdict
    # Store newly public content, not just its ID, to reconstruct the next KB.
    revealed_clue: Clue

    @property
    def revealed_clue_id(self) -> str:
        return self.revealed_clue.id


@dataclass
class DeductionTrace:
    puzzle_id: str
    variable_map: dict[str, int]
    initial_state: PublicState
    steps: list[DeductionStep] = field(default_factory=list)
    # Includes final consistency/UNKNOWN checks, errors, or a failed step's
    # queries which did not result in an accepted reveal. Do not lose SAT calls.
    final_queries: tuple[SatQuery, ...] = ()
    outcome: RunOutcome | None = None
    schema_version: int = field(default=1, init=False)

    def to_dict(self) -> dict:
        """Whitelist public fields; never serialize a whole Engine or Puzzle."""
        if type(self.initial_state) is not PublicState:
            raise TypeError("Trace initial_state must be a PublicState")
        public = self.initial_state
        initial_state = {
            "size": public.size,
            "characters": [
                {"cell": c.cell, "name": c.name, "profession": c.profession}
                for c in public.characters
            ],
            "revealed_clues": [asdict(c) for c in public.revealed_clues],
            "known_verdicts": dict(public.known_verdicts),
        }
        return {
            "schema_version": self.schema_version,
            "puzzle_id": self.puzzle_id,
            "variable_map": self.variable_map.copy(),
            "initial_state": initial_state,
            "steps": [
                {**asdict(step), "revealed_clue_id": step.revealed_clue_id}
                for step in self.steps
            ],
            "final_queries": [asdict(q) for q in self.final_queries],
            "outcome": self.outcome,
        }


def write_trace(trace: DeductionTrace, path: Path) -> None:
    """Export UTF-8 JSON; caller chooses the path (temporary runs: outputs/)."""
    content = json.dumps(trace.to_dict(), ensure_ascii=False, indent=2, allow_nan=False)
    path.write_text(content + "\n", encoding="utf-8")
