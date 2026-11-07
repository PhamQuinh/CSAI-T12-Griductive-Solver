"""The engine owns hidden data; submissions must be proved from a public snapshot."""

from griductive.core.models import PublicState, Verdict
from .models import Puzzle, SubmissionStatus


class GameEngine:
    def __init__(self, puzzle: Puzzle) -> None:
        self._puzzle = puzzle

    def public_state(self) -> PublicState:
        raise NotImplementedError("Build a snapshot without hidden fields")

    def submit(self, cell: str, verdict: Verdict) -> SubmissionStatus:
        """Verify entailment independently; rejected verdicts must not mutate state.

        Raise InvalidActionError for invalid cells, UNKNOWN, or revealed cards.
        Proof contradicting the stored solution raises RuntimeError without
        revealing. NOT_PROVABLE/CONTRADICTED are normal logical outcomes;
        INCONSISTENT is distinct from a SolverTimeoutError, which propagates.
        """
        raise NotImplementedError("Verify against current public KB, then reveal")

    def restart(self) -> None:
        raise NotImplementedError("Restore exactly the initial public state")
