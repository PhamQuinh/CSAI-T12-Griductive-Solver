"""DPLL contract. No SAT library may replace the required implementation."""

from dataclasses import dataclass
from griductive.logic.cnf import CNF, Literal


@dataclass(frozen=True)
class SolverStats:
    """Per-call measurements; see experiments/README.md for counting rules."""
    decisions: int = 0
    propagations: int = 0
    backtracks: int = 0
    runtime_seconds: float = 0.0


@dataclass(frozen=True)
class SatResult:
    satisfiable: bool
    assignment: dict[int, bool] | None
    stats: SolverStats


def solve(
    cnf: CNF,
    assumptions: tuple[Literal, ...] = (),
    *,
    timeout_seconds: float | None = None,
) -> SatResult:
    """Return a complete SAT model; do not mutate the KB or retain assumptions.

    Use perf_counter for elapsed time. A positive timeout applies to this call;
    None means no limit. On expiry raise core.errors.SolverTimeoutError with
    partial stats. A timeout is neither UNSAT nor a gameplay terminal verdict.
    Invalid CNF/assumptions or a nonpositive timeout raise ValueError.
    """
    raise NotImplementedError("Implement unit propagation, conflict, branching, backtracking")
