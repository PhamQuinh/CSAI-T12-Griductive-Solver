"""Entailment queries over PublicState only; no imports from griductive.game."""

from dataclasses import dataclass
from enum import Enum
from math import isfinite
from typing import Protocol

from griductive.core.errors import PuzzleValidationError, SolverTimeoutError
from griductive.core.models import Character, PublicState, Verdict
from griductive.core.variables import cell_to_variable, ordered_cells
from griductive.logic.cnf import CNF, Literal
from griductive.logic.encoder import encode_public_state
from griductive.sat.dpll import SatResult, solve

from .trace import QueryCaller, QueryOutcome, SatQuery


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


class StateEncoder(Protocol):
    def __call__(self, state: PublicState) -> CNF: ...


class SatSolver(Protocol):
    def __call__(
        self, cnf: CNF, assumptions: tuple[Literal, ...] = (),
        *, timeout_seconds: float | None = None,
    ) -> SatResult: ...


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
    """Prove verdicts using only a public snapshot and injected logical tools.

    Defaults use the project's encoder and DPLL (still owned by Tasks C/B).
    Tests can supply independent small-CNF encoders and an exhaustive oracle;
    no test implementation is used as a production fallback.
    """

    def __init__(
        self,
        *,
        encoder: StateEncoder | None = None,
        sat_solver: SatSolver | None = None,
        sat_timeout_seconds: float | None = None,
    ) -> None:
        if encoder is not None and not callable(encoder):
            raise TypeError("encoder must be callable")
        if sat_solver is not None and not callable(sat_solver):
            raise TypeError("sat_solver must be callable")
        if sat_timeout_seconds is not None and (
            isinstance(sat_timeout_seconds, bool)
            or not isinstance(sat_timeout_seconds, (int, float))
            or not isfinite(sat_timeout_seconds)
            or sat_timeout_seconds <= 0
        ):
            raise ValueError("sat_timeout_seconds must be finite and positive, or None")
        self._encoder = encode_public_state if encoder is None else encoder
        self._sat_solver = solve if sat_solver is None else sat_solver
        self._sat_timeout_seconds = sat_timeout_seconds

    @staticmethod
    def _unresolved_cells(state: PublicState) -> tuple[str, ...]:
        """Check public board metadata, not clue semantics (the encoder's task)."""
        if type(state) is not PublicState:
            raise TypeError("LogicAgent accepts a PublicState, not a complete puzzle")
        cells = ordered_cells(state.size)
        if not all(isinstance(character, Character) for character in state.characters):
            raise PuzzleValidationError("Public characters must be Character objects")
        supplied = tuple(character.cell for character in state.characters)
        for cell in supplied:
            cell_to_variable(cell, state.size)
        if len(supplied) != len(cells) or set(supplied) != set(cells):
            raise PuzzleValidationError("Public characters must cover the board exactly once")
        known = set()
        for item in state.known_verdicts:
            if not isinstance(item, tuple) or len(item) != 2:
                raise PuzzleValidationError("Known verdicts must be (cell, Verdict) pairs")
            cell, verdict = item
            cell_to_variable(cell, state.size)
            if cell in known:
                raise PuzzleValidationError(f"Duplicate known verdict for {cell}")
            if not isinstance(verdict, Verdict) or verdict is Verdict.UNKNOWN:
                raise PuzzleValidationError(f"Known verdict for {cell} must be determined")
            known.add(cell)
        return tuple(cell for cell in cells if cell not in known)

    def _query(
        self, cnf: CNF, assumptions: tuple[Literal, ...],
        caller: QueryCaller, queries: list[SatQuery],
    ) -> bool:
        try:
            result = self._sat_solver(
                cnf, assumptions, timeout_seconds=self._sat_timeout_seconds
            )
        except SolverTimeoutError as error:
            timed_out = SatQuery(caller, assumptions, QueryOutcome.TIMEOUT, error.stats)
            # Replace lower-level context with this classify invocation's trail.
            # Its final record already carries the failing call's partial stats.
            raise SolverTimeoutError(
                error.stats, queries=(*queries, timed_out)
            ) from error
        if not isinstance(result, SatResult) or type(result.satisfiable) is not bool:
            raise TypeError("SAT solver must return SatResult with a Boolean satisfiable flag")
        outcome = QueryOutcome.SAT if result.satisfiable else QueryOutcome.UNSAT
        queries.append(SatQuery(caller, assumptions, outcome, result.stats))
        return result.satisfiable

    def classify(
        self, state: PublicState, *, caller: QueryCaller = QueryCaller.AGENT
    ) -> Classification:
        """Check consistency, then both polarities for every unresolved cell.

        Label every query with caller. Use core.variables for IDs and ordering.
        On timeout, re-raise SolverTimeoutError carrying all queries from this
        invocation, including the timed-out query exactly once. Previous calls
        must not contaminate this invocation's query history.
        """
        if not isinstance(caller, QueryCaller):
            raise TypeError("caller must be QueryCaller.AGENT or QueryCaller.ENGINE")
        unresolved = self._unresolved_cells(state)
        cnf = self._encoder(state)
        if not isinstance(cnf, CNF):
            raise TypeError("Encoder must return CNF")
        if (type(cnf.primary_count) is not int
                or cnf.primary_count != state.size * state.size
                or type(cnf.auxiliary_count) is not int or cnf.auxiliary_count < 0):
            raise RuntimeError("Encoder must reserve size*size primary IDs and nonnegative auxiliary count")
        queries: list[SatQuery] = []
        if not self._query(cnf, (), caller, queries):
            return Classification(False, (), tuple(queries))
        verdicts = []
        for cell in unresolved:
            variable = cell_to_variable(cell, state.size)
            can_be_innocent = self._query(cnf, (-variable,), caller, queries)
            can_be_criminal = self._query(cnf, (variable,), caller, queries)
            if not can_be_innocent and not can_be_criminal:
                raise RuntimeError(
                    f"SAT solver contradicted its consistency result for {cell}"
                )
            verdict = (
                Verdict.CRIMINAL if not can_be_innocent
                else Verdict.INNOCENT if not can_be_criminal
                else Verdict.UNKNOWN
            )
            verdicts.append((cell, verdict))
        return Classification(True, tuple(verdicts), tuple(queries))

    def next_move(self, state: PublicState) -> MoveDecision:
        """Choose a forced verdict, or explicitly distinguish each terminal state."""
        classification = self.classify(state)
        if not classification.consistent:
            return MoveDecision(MoveStatus.INCONSISTENT, queries=classification.queries)
        if not classification.verdicts:
            return MoveDecision(MoveStatus.SOLVED, queries=classification.queries)
        for cell, verdict in classification.verdicts:
            if verdict is not Verdict.UNKNOWN:
                return MoveDecision(MoveStatus.FORCED, cell, verdict, classification.queries)
        return MoveDecision(MoveStatus.STUCK, queries=classification.queries)
