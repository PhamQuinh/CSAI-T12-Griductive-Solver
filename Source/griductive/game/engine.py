"""The engine owns hidden data; submissions must be proved from a public snapshot."""

from __future__ import annotations

from typing import TYPE_CHECKING

from griductive.core.models import PublicState, Verdict
from .models import Puzzle, SubmissionResult

if TYPE_CHECKING:
    from griductive.agent.solver import PublicClassifier


class GameEngine:
    def __init__(self, puzzle: Puzzle, *, classify_public: PublicClassifier) -> None:
        self._puzzle = puzzle
        self._classify_public = classify_public

    def public_state(self) -> PublicState:
        raise NotImplementedError("Build a snapshot without hidden fields")

    def submit(self, cell: str, verdict: Verdict) -> SubmissionResult:
        """Verify entailment independently; rejected verdicts must not mutate state.

        After action validation, call the injected classifier with a fresh
        public snapshot and caller=QueryCaller.ENGINE. Convert its public
        verdict into SubmissionStatus and return its queries unchanged.
        ACCEPTED carries the newly revealed Clue; all other results carry None.
        Validate/prove before changing any card, known verdict, or clue set.

        Raise InvalidActionError for invalid cells, UNKNOWN, or revealed cards.
        Proof contradicting the stored solution raises RuntimeError without
        revealing. NOT_PROVABLE/CONTRADICTED are normal logical outcomes;
        INCONSISTENT is distinct from a SolverTimeoutError, which propagates
        with ENGINE queries, without changing state. No fallback to secret labels.
        """
        raise NotImplementedError("Verify against current public KB, then reveal")

    def restart(self) -> None:
        raise NotImplementedError("Restore exactly the initial public state")
