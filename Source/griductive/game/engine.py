"""The engine owns hidden data; submissions must be proved from a public snapshot."""

from __future__ import annotations

from typing import TYPE_CHECKING

from griductive.agent.solver import Classification
from griductive.agent.trace import QueryCaller
from griductive.core.errors import InvalidActionError
from griductive.core.models import Character, Clue, PublicState, Verdict
from griductive.core.variables import cell_to_variable

from .models import Card, Puzzle, SubmissionResult, SubmissionStatus

if TYPE_CHECKING:
    from griductive.agent.solver import PublicClassifier


class GameEngine:
    def __init__(self, puzzle: Puzzle, *, classify_public: PublicClassifier) -> None:
        if not isinstance(puzzle, Puzzle):
            raise TypeError(f"Expected Puzzle instance, got {type(puzzle).__name__}")
        if not callable(classify_public):
            raise TypeError("classify_public must be callable")

        self._puzzle = puzzle
        self._classify_public = classify_public
        self._cards_by_cell: dict[str, Card] = {
            card.character.cell: card for card in puzzle.cards
        }
        self._characters: tuple[Character, ...] = tuple(
            card.character for card in puzzle.cards
        )
        self._revealed_set: set[str] = set()
        self._known_verdicts: list[tuple[str, Verdict]] = []
        self._revealed_clues: list[Clue] = []
        self.restart()

    def public_state(self) -> PublicState:
        """Build an immutable public snapshot without exposing hidden fields."""
        return PublicState(
            size=self._puzzle.size,
            characters=self._characters,
            revealed_clues=tuple(self._revealed_clues),
            known_verdicts=tuple(self._known_verdicts),
        )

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
        if not isinstance(cell, str):
            raise InvalidActionError(f"Cell must be a string, got {cell!r}")
        try:
            cell_to_variable(cell, self._puzzle.size)
        except Exception as err:
            raise InvalidActionError(f"Invalid cell {cell!r} for size {self._puzzle.size}") from err

        if not isinstance(verdict, Verdict) or verdict is Verdict.UNKNOWN:
            raise InvalidActionError(f"Cannot submit {verdict!r}; must be CRIMINAL or INNOCENT")

        if cell in self._revealed_set:
            raise InvalidActionError(f"Cell {cell!r} is already revealed")

        classification = self._classify_public(self.public_state(), caller=QueryCaller.ENGINE)
        if not isinstance(classification, Classification):
            raise TypeError(
                f"classify_public must return a Classification instance, got {type(classification).__name__}"
            )

        queries = tuple(classification.queries)

        if not classification.consistent:
            return SubmissionResult(SubmissionStatus.INCONSISTENT, queries=queries)

        proved_verdicts = dict(classification.verdicts)
        proved = proved_verdicts.get(cell, Verdict.UNKNOWN)

        if proved is Verdict.UNKNOWN:
            return SubmissionResult(SubmissionStatus.NOT_PROVABLE, queries=queries)

        if proved != verdict:
            return SubmissionResult(SubmissionStatus.CONTRADICTED, queries=queries)

        card = self._cards_by_cell[cell]
        if proved != card.hidden_status:
            raise RuntimeError(
                f"Entailment proof ({proved}) contradicts stored solution ({card.hidden_status}) for {cell}"
            )

        result = SubmissionResult(
            SubmissionStatus.ACCEPTED,
            queries=queries,
            revealed_clue=card.hidden_clue,
        )

        self._revealed_set.add(cell)
        self._known_verdicts.append((cell, verdict))
        self._revealed_clues.append(card.hidden_clue)

        return result

    def restart(self) -> None:
        """Restore exactly the initial public state."""
        self._revealed_set = set(self._puzzle.initially_revealed)
        self._known_verdicts = [
            (c, self._cards_by_cell[c].hidden_status)
            for c in self._puzzle.initially_revealed
        ]
        self._revealed_clues = [
            self._cards_by_cell[c].hidden_clue
            for c in self._puzzle.initially_revealed
        ]
