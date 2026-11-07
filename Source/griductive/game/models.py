"""Full puzzle data. Do not pass these objects to the Logic Agent."""

from dataclasses import dataclass
from enum import Enum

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
