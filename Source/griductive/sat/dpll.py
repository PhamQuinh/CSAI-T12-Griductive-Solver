"""DPLL SAT solver (Task B): unit propagation, conflict detection, deterministic
branching and recursive backtracking. No SAT library is used.

Counting conventions (agreed in experiments/README.md):
  decisions    - +1 each time a value is tried for a branching variable; trying
                 True then False counts 2.
  propagations - +1 each time a still-unassigned variable is forced by unit
                 propagation. Unit clauses of the original CNF count; assumptions
                 are assigned up front and do NOT count.
  backtracks   - +1 per tried branch concluded UNSAT and abandoned; a parent
                 returning UNSAT adds nothing by itself.
  runtime      - perf_counter seconds from entering solve() until it returns or
                 times out (validation, assumptions and propagation included).
  Filling variables that no clause constrains happens after the formula is
  satisfied and is not a decision.

Deadline rule: the deadline is checked after validation, periodically inside
every long loop (validation, normalization, clause simplification, propagation),
at every branching step, and right before any SAT/UNSAT result is returned. A
result is never returned once the deadline has passed; SolverTimeoutError is
raised instead.
"""

from dataclasses import dataclass
from time import perf_counter

from griductive.core.errors import SolverTimeoutError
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


_Clause = tuple[Literal, ...]
_CHECK_EVERY = 1024  # clauses processed between deadline checks in long loops


class _Run:
    """Mutable bookkeeping for exactly one solve() call."""

    __slots__ = ("decisions", "propagations", "backtracks", "start", "deadline", "ticks")

    def __init__(self, timeout_seconds: float | None, start: float) -> None:
        self.decisions = 0
        self.propagations = 0
        self.backtracks = 0
        self.ticks = 0
        self.start = start
        self.deadline = None if timeout_seconds is None else start + timeout_seconds

    def snapshot(self) -> SolverStats:
        return SolverStats(self.decisions, self.propagations, self.backtracks,
                           perf_counter() - self.start)

    def check_deadline(self) -> None:
        if self.deadline is not None and perf_counter() >= self.deadline:
            raise SolverTimeoutError(self.snapshot())

    def tick(self) -> None:
        """Cheap periodic deadline check for per-clause loops."""
        self.ticks += 1
        if self.ticks % _CHECK_EVERY == 0:
            self.check_deadline()


def _is_int(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _validate_timeout(timeout_seconds: float | None) -> None:
    if timeout_seconds is not None:
        if (isinstance(timeout_seconds, bool) or not isinstance(timeout_seconds, (int, float))
                or not timeout_seconds > 0):
            raise ValueError("timeout_seconds must be a positive number or None")


def _validate(cnf: CNF, assumptions: tuple[Literal, ...],
              run: _Run) -> tuple[Literal, ...]:
    if not isinstance(cnf, CNF):
        raise ValueError("cnf must be a CNF instance")
    if (not _is_int(cnf.primary_count) or not _is_int(cnf.auxiliary_count)
            or cnf.primary_count < 0 or cnf.auxiliary_count < 0):
        raise ValueError("primary_count and auxiliary_count must be non-negative integers")
    limit = cnf.variable_count
    if not isinstance(cnf.clauses, tuple):
        raise ValueError("cnf.clauses must be a tuple")
    for clause in cnf.clauses:
        run.tick()
        if not isinstance(clause, tuple):
            raise ValueError(f"clause must be a tuple: {clause!r}")
        for lit in clause:
            if not _is_int(lit) or lit == 0 or abs(lit) > limit:
                raise ValueError(f"invalid literal {lit!r} (variables are 1..{limit})")
    if not isinstance(assumptions, (tuple, list)):
        raise ValueError("assumptions must be a tuple of literals")
    for lit in assumptions:
        if not _is_int(lit) or lit == 0 or abs(lit) > limit:
            raise ValueError(f"invalid assumption {lit!r} (variables are 1..{limit})")
    return tuple(assumptions)


def _normalize(clauses: tuple[_Clause, ...], run: _Run) -> list[_Clause] | None:
    """Drop duplicate literals and tautologies. None means an empty clause (UNSAT)."""
    out: list[_Clause] = []
    for clause in clauses:
        run.tick()
        lits: list[Literal] = []
        for lit in clause:
            if lit not in lits:
                lits.append(lit)
        if not lits:
            return None
        if any(-lit in lits for lit in lits):
            continue
        out.append(tuple(lits))
    return out


def _simplify(clauses: list[_Clause], lit: Literal, run: _Run) -> list[_Clause] | None:
    """Make `lit` true. Returns None when an empty clause appears (conflict)."""
    out: list[_Clause] = []
    for clause in clauses:
        run.tick()
        if lit in clause:
            continue
        if -lit in clause:
            reduced = tuple(x for x in clause if x != -lit)
            if not reduced:
                return None
            out.append(reduced)
        else:
            out.append(clause)
    return out


def _propagate(clauses: list[_Clause], assignment: dict[int, bool],
               run: _Run) -> list[_Clause] | None:
    while True:
        run.check_deadline()
        unit = next((c[0] for c in clauses if len(c) == 1), None)
        if unit is None:
            return clauses
        assignment[abs(unit)] = unit > 0
        run.propagations += 1
        clauses = _simplify(clauses, unit, run)
        if clauses is None:
            return None


def _search(clauses: list[_Clause], assignment: dict[int, bool], run: _Run) -> bool:
    run.check_deadline()
    clauses = _propagate(clauses, assignment, run)
    if clauses is None:
        return False
    if not clauses:
        return True
    # Deterministic selection: smallest variable id still occurring in the formula.
    var = min(abs(lit) for clause in clauses for lit in clause)
    for value in (True, False):
        saved = dict(assignment)
        run.decisions += 1
        assignment[var] = value
        reduced = _simplify(clauses, var if value else -var, run)
        if reduced is not None and _search(reduced, assignment, run):
            return True
        run.backtracks += 1
        assignment.clear()
        assignment.update(saved)
    return False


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

    The model covers every variable 1..primary_count+auxiliary_count; variables
    that no clause constrains are set to False. No SAT/UNSAT result is returned
    after the deadline has passed (see the module docstring).
    """
    start = perf_counter()  # runtime counts from entering solve()
    _validate_timeout(timeout_seconds)
    run = _Run(timeout_seconds, start)
    assumptions = _validate(cnf, assumptions, run)
    run.check_deadline()

    def unsat() -> SatResult:
        run.check_deadline()
        return SatResult(False, None, run.snapshot())

    clauses = _normalize(cnf.clauses, run)
    if clauses is None:
        return unsat()

    assignment: dict[int, bool] = {}
    for lit in assumptions:
        var, value = abs(lit), lit > 0
        if assignment.get(var, value) != value:
            return unsat()  # contradictory assumptions
        assignment[var] = value
    for lit in assumptions:
        clauses = _simplify(clauses, lit, run)
        if clauses is None:
            return unsat()

    if not _search(clauses, assignment, run):
        return unsat()
    run.check_deadline()
    model: dict[int, bool] = {}
    for variable in range(1, cnf.variable_count + 1):
        run.tick()
        model[variable] = assignment.get(variable, False)
    run.check_deadline()
    return SatResult(True, model, run.snapshot())
