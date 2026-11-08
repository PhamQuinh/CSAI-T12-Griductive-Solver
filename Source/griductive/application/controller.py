"""Public-state orchestration shared by the GUI and experiment runner."""

from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from threading import Lock
from typing import Protocol

from griductive.agent.solver import MoveDecision, MoveStatus
from griductive.agent.trace import (
    DeductionStep, DeductionTrace, QueryCaller, QueryOutcome, RunOutcome,
    SatQuery, write_trace,
)
from griductive.core.errors import InvalidActionError, SolverTimeoutError
from griductive.core.models import PublicState, Verdict, validate_public_state
from griductive.core.variables import cell_to_variable, ordered_cells
from griductive.game.models import SubmissionResult, SubmissionStatus


class PublicGame(Protocol):
    """Only these public methods are available to the controller."""

    def public_state(self) -> PublicState: ...
    def submit(self, cell: str, verdict: Verdict) -> SubmissionResult: ...
    def restart(self) -> None: ...


class MoveAgent(Protocol):
    def next_move(self, state: PublicState) -> MoveDecision: ...


class GameController:
    def __init__(self, engine: PublicGame, agent: MoveAgent, *, puzzle_id: str) -> None:
        if not isinstance(puzzle_id, str) or not puzzle_id.strip():
            raise ValueError("puzzle_id must be a nonempty string")
        self._engine = engine
        self._agent = agent
        self._puzzle_id = puzzle_id
        self._lock = Lock()
        self._session_id = 0
        self._terminal_decision: MoveDecision | None = None
        self.start_session()

    @property
    def engine(self) -> PublicGame:
        return self._engine

    @property
    def trace(self) -> DeductionTrace:
        """Read for UI/metrics; callers must not mutate this session history."""
        return self._trace

    @contextmanager
    def _operation(self):
        if not self._lock.acquire(blocking=False):
            raise InvalidActionError("Controller is busy; wait for the current operation")
        try:
            yield
        finally:
            self._lock.release()

    def _snapshot(self) -> PublicState:
        state = self._engine.public_state()
        validate_public_state(state)
        return state

    def _reset_session(self, state: PublicState) -> DeductionTrace:
        self._trace = DeductionTrace(
            self._puzzle_id,
            {cell: cell_to_variable(cell, state.size) for cell in ordered_cells(state.size)},
            state,
        )
        self._expected_state = state
        self._terminal_decision = None
        self._session_id += 1
        return self._trace

    def start_session(self) -> DeductionTrace:
        """Start a fresh trace from the current public state, without restarting game."""
        with self._operation():
            return self._reset_session(self._snapshot())

    @staticmethod
    def _validate_queries(queries: tuple[SatQuery, ...], caller: QueryCaller) -> None:
        if not isinstance(queries, tuple) or not all(isinstance(q, SatQuery) for q in queries):
            raise TypeError("Queries must be a tuple of SatQuery")
        if any(q.caller is not caller or q.outcome not in
               (QueryOutcome.SAT, QueryOutcome.UNSAT) for q in queries):
            raise RuntimeError("A normal result must contain correctly labelled SAT/UNSAT queries")

    @classmethod
    def _validate_decision(cls, decision: MoveDecision, state: PublicState) -> None:
        if not isinstance(decision, MoveDecision) or not isinstance(decision.status, MoveStatus):
            raise TypeError("Agent must return a MoveDecision with a MoveStatus")
        cls._validate_queries(decision.queries, QueryCaller.AGENT)
        unresolved = validate_public_state(state)
        if decision.status is MoveStatus.FORCED:
            if decision.cell not in unresolved or not isinstance(decision.verdict, Verdict) or decision.verdict is Verdict.UNKNOWN:
                raise RuntimeError("FORCED requires an unresolved cell and a determined verdict")
        else:
            if decision.cell is not None or decision.verdict is not None:
                raise RuntimeError("Terminal decisions must not carry a cell/verdict")
            if decision.status is MoveStatus.SOLVED and unresolved:
                raise RuntimeError("Agent claimed SOLVED while unresolved cells remain")
            if decision.status is MoveStatus.STUCK and not unresolved:
                raise RuntimeError("Agent claimed STUCK on a fully revealed board")

    def hint(self) -> MoveDecision:
        """Query the current snapshot, without submitting or modifying any trace."""
        with self._operation():
            state = self._snapshot()
            decision = self._agent.next_move(state)
            self._validate_decision(decision, state)
            return decision

    @staticmethod
    def _verify_reveal(before: PublicState, after: PublicState,
                       decision: MoveDecision, result: SubmissionResult) -> None:
        if before.size != after.size or before.characters != after.characters:
            raise RuntimeError("Engine changed board metadata during a reveal")
        expected_verdicts = dict(before.known_verdicts)
        expected_verdicts[decision.cell] = decision.verdict
        if dict(after.known_verdicts) != expected_verdicts:
            raise RuntimeError("Engine must add exactly the submitted verdict")
        clues = {clue.id: clue for clue in before.revealed_clues}
        new_clue = result.revealed_clue
        if new_clue is None or new_clue.id in clues:
            raise RuntimeError("Engine must reveal exactly one new clue")
        clues[new_clue.id] = new_clue
        if {clue.id: clue for clue in after.revealed_clues} != clues:
            raise RuntimeError("Engine snapshot does not match its revealed clue")

    @staticmethod
    def _error_queries(error: Exception) -> tuple[SatQuery, ...]:
        queries = getattr(error, "queries", ())
        if isinstance(queries, tuple) and all(isinstance(q, SatQuery) for q in queries):
            return queries
        return ()  # Unknown measurements must not be fabricated.

    def _step(self, expected_session: int | None = None) -> MoveDecision:
        with self._operation():
            if expected_session is not None and expected_session != self._session_id:
                raise InvalidActionError("Session changed; discard the old Auto Solve iterator")
            try:
                before = self._snapshot()
            except Exception:
                # An unreadable/invalid snapshot is an Engine contract failure,
                # not an unfinished or successful run with a usable state.
                self._trace.outcome = RunOutcome.ERROR
                raise
            if before != self._expected_state:
                raise InvalidActionError("Game changed outside this session; call start_session first")
            if self._trace.outcome in (RunOutcome.TIMEOUT, RunOutcome.ERROR):
                raise InvalidActionError("This session failed; start a new session or restart")
            if self._terminal_decision is not None:
                return self._terminal_decision  # Do not replay final SAT calls.

            queries: tuple[SatQuery, ...] = ()
            caller = QueryCaller.AGENT
            try:
                decision = self._agent.next_move(before)
                if isinstance(decision, MoveDecision):
                    self._validate_queries(decision.queries, QueryCaller.AGENT)
                    queries = decision.queries
                self._validate_decision(decision, before)
                if self._snapshot() != before:
                    raise RuntimeError("Game changed while Agent was proving a verdict")
                if decision.status is not MoveStatus.FORCED:
                    outcomes = {MoveStatus.SOLVED: RunOutcome.SOLVED,
                                MoveStatus.STUCK: RunOutcome.STUCK,
                                MoveStatus.INCONSISTENT: RunOutcome.INCONSISTENT}
                    self._trace.final_queries = queries
                    self._trace.outcome = outcomes[decision.status]
                    self._terminal_decision = decision
                    return decision

                caller = QueryCaller.ENGINE
                result = self._engine.submit(decision.cell, decision.verdict)
                if not isinstance(result, SubmissionResult):
                    raise TypeError("Engine.submit must return SubmissionResult")
                self._validate_queries(result.queries, QueryCaller.ENGINE)
                queries += result.queries
                after = self._snapshot()
                if result.status is not SubmissionStatus.ACCEPTED:
                    if after != before:
                        raise RuntimeError("Engine mutated the game after rejecting a verdict")
                    raise RuntimeError(f"Engine rejected a proved verdict: {result.status.value}")
                self._verify_reveal(before, after, decision, result)
                self._trace.steps.append(DeductionStep(
                    len(self._trace.steps) + 1,
                    tuple(clue.id for clue in before.revealed_clues),
                    queries, decision.cell, decision.verdict, result.revealed_clue,
                ))
                self._expected_state = after
                return decision
            except SolverTimeoutError as error:
                trail = self._error_queries(error)
                self._trace.final_queries = queries + trail
                self._trace.outcome = RunOutcome.TIMEOUT
                if (not trail or trail[-1].outcome is not QueryOutcome.TIMEOUT
                        or any(q.caller is not caller for q in trail)
                        or any(q.outcome not in (QueryOutcome.SAT, QueryOutcome.UNSAT)
                               for q in trail[:-1])
                        or trail[-1].stats != error.stats):
                    self._trace.final_queries = queries  # Do not retain untrusted measurements.
                    self._trace.outcome = RunOutcome.ERROR
                    raise RuntimeError("Timeout must carry operation-scoped query context") from error
                raise
            except Exception as error:
                self._trace.final_queries = queries + self._error_queries(error)
                self._trace.outcome = RunOutcome.ERROR
                raise

    def step(self) -> MoveDecision:
        """Perform at most one accepted reveal, or return a terminal decision."""
        return self._step()

    def iter_solve(self) -> Iterator[MoveDecision]:
        """Yield each move and final decision; no UI delay and no lock across yield.

        Stop consuming to pause. A start_session/restart invalidates the old
        iterator so it cannot accidentally resume into a new game session.
        """
        with self._operation():
            session = self._session_id

        def iterate():
            while True:
                decision = self._step(expected_session=session)
                yield decision
                if decision.status is not MoveStatus.FORCED:
                    return

        return iterate()

    def restart(self) -> DeductionTrace:
        """Restart Engine first; replace trace only after a valid snapshot is read."""
        with self._operation():
            self._engine.restart()
            return self._reset_session(self._snapshot())

    def export_trace(self, path: Path) -> None:
        """Export a consistent trace; caller supplies an existing parent directory."""
        with self._operation():
            write_trace(self._trace, path)
