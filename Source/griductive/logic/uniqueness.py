"""Offline check over the complete clue set; never force the hidden solution."""

from dataclasses import dataclass
from enum import Enum

from griductive.core.errors import SolverTimeoutError
from griductive.sat.dpll import SatResult, solve
from .cnf import CNF


class Uniqueness(str, Enum):
    NO_SOLUTION = "NO_SOLUTION"
    UNIQUE = "UNIQUE"
    MULTIPLE = "MULTIPLE"


@dataclass(frozen=True)
class UniquenessReport:
    """Verdict plus the real SAT results, so experiments can count both calls."""
    status: Uniqueness
    first: SatResult
    second: SatResult | None = None  # None when the first call is UNSAT


class UniquenessTimeoutError(SolverTimeoutError):
    """A SAT call inside the uniqueness check timed out.

    `stats` (inherited) are the partial stats of exactly the call that timed
    out, never a sum over calls. `completed_results` holds the SatResult of every
    call that finished before it: empty if the first call timed out, one result
    if the second call timed out. A caller adds the completed results and
    `error.stats` exactly once each.
    """

    def __init__(self, stats, completed_results=(), queries=()):
        super().__init__(stats, queries=queries)
        self.completed_results = tuple(completed_results)


def _timeout_from(error: SolverTimeoutError, completed: tuple[SatResult, ...]):
    return UniquenessTimeoutError(
        error.stats, completed, queries=getattr(error, "queries", ())
    )


def check_uniqueness_detailed(
    full_clue_cnf: CNF, *, timeout_seconds: float | None = None
) -> UniquenessReport:
    """Two SAT calls: find a model, block its PRIMARY assignment only, solve again.

    Auxiliary variables are never blocked: a free auxiliary variable must not
    make a puzzle look non-unique. `timeout_seconds` applies to each call. If a
    call times out, UniquenessTimeoutError carries the results of the calls that
    already finished (see that class).
    """
    try:
        first = solve(full_clue_cnf, timeout_seconds=timeout_seconds)
    except SolverTimeoutError as error:
        raise _timeout_from(error, ()) from error
    if not first.satisfiable:
        return UniquenessReport(Uniqueness.NO_SOLUTION, first)
    assert first.assignment is not None
    block = tuple(
        -v if first.assignment[v] else v
        for v in range(1, full_clue_cnf.primary_count + 1)
    )
    blocked = CNF(
        clauses=full_clue_cnf.clauses + (block,),
        primary_count=full_clue_cnf.primary_count,
        auxiliary_count=full_clue_cnf.auxiliary_count,
    )
    try:
        second = solve(blocked, timeout_seconds=timeout_seconds)
    except SolverTimeoutError as error:
        raise _timeout_from(error, (first,)) from error
    status = Uniqueness.MULTIPLE if second.satisfiable else Uniqueness.UNIQUE
    return UniquenessReport(status, first, second)


def check_uniqueness(full_clue_cnf: CNF) -> Uniqueness:
    """Find a model and block its primary-variable assignment only, then solve again."""
    return check_uniqueness_detailed(full_clue_cnf).status