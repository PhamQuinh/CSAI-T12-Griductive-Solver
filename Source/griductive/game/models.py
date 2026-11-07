"""Full puzzle data. Do not pass these objects to the Logic Agent."""

from dataclasses import dataclass
from enum import Enum

from griductive.agent.trace import QueryCaller, QueryOutcome, SatQuery
from griductive.core.models import Character, Clue, Verdict


@dataclass(frozen=True)
class Card:
    character: Character
    hidden_status: Verdict
    hidden_clue: Clue


@dataclass(frozen=True)
class Puzzle:
    id: str
    size: int
    cards: tuple[Card, ...]
    initially_revealed: tuple[str, ...]


class SubmissionStatus(str, Enum):
    ACCEPTED = "ACCEPTED"
    NOT_PROVABLE = "NOT_PROVABLE"
    CONTRADICTED = "CONTRADICTED"
    INCONSISTENT = "INCONSISTENT"


@dataclass(frozen=True)
class SubmissionResult:
    """Public-only response to a submission, not a proof verifier itself.

    Only ACCEPTED may carry a newly public clue. Runtime checks catch boundary
    mistakes before a rejected response can accidentally expose hidden content.
    """

    status: SubmissionStatus
    queries: tuple[SatQuery, ...] = ()
    revealed_clue: Clue | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.status, SubmissionStatus):
            raise TypeError("SubmissionResult.status must be a SubmissionStatus")
        if not isinstance(self.queries, tuple) or not all(
            isinstance(query, SatQuery) for query in self.queries
        ):
            raise TypeError("SubmissionResult.queries must be a tuple of SatQuery")
        if any(query.caller is not QueryCaller.ENGINE for query in self.queries):
            raise ValueError("Submission results may contain ENGINE queries only")
        if any(query.outcome not in (QueryOutcome.SAT, QueryOutcome.UNSAT)
               for query in self.queries):
            raise ValueError("A timed-out submission must raise SolverTimeoutError")
        if self.status is SubmissionStatus.ACCEPTED:
            if not isinstance(self.revealed_clue, Clue):
                raise ValueError("An ACCEPTED submission must provide its revealed clue")
        elif self.revealed_clue is not None:
            raise ValueError("Rejected/inconsistent submissions must not expose a clue")
