"""DPLL contract. No SAT library may replace the required implementation."""

from dataclasses import dataclass
from griductive.logic.cnf import CNF, Literal


@dataclass(frozen=True)
class SolverStats:
    decisions: int = 0
    propagations: int = 0
    backtracks: int = 0
    runtime_seconds: float = 0.0


@dataclass(frozen=True)
class SatResult:
    satisfiable: bool
    assignment: dict[int, bool] | None
    stats: SolverStats


def solve(cnf: CNF, assumptions: tuple[Literal, ...] = ()) -> SatResult:
    """Return a complete assignment for SAT; isolate assumptions from the input KB."""
    raise NotImplementedError("Implement unit propagation, conflict, branching, backtracking")
