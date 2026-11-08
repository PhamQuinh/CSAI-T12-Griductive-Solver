"""Immutable public data shared by the engine, agent, and presentation layer."""

from dataclasses import dataclass
from enum import Enum

from .errors import PuzzleValidationError
from .variables import cell_to_variable, ordered_cells


class Verdict(str, Enum):
    CRIMINAL = "CRIMINAL"
    INNOCENT = "INNOCENT"
    UNKNOWN = "UNKNOWN"


class ClueType(str, Enum):
    FACT = "FACT"
    SAME = "SAME"
    DIFFERENT = "DIFFERENT"
    EXACTLY = "EXACTLY"
    AT_LEAST = "AT_LEAST"
    AT_MOST = "AT_MOST"
    # PARITY is a proposed extension, not implemented.
    PARITY = "PARITY"


class RegionType(str, Enum):
    ROW = "ROW"
    COLUMN = "COLUMN"
    NEIGHBORS = "NEIGHBORS"
    EXPLICIT = "EXPLICIT"
    # COMMON_NEIGHBORS is a proposed extension, not implemented.
    COMMON_NEIGHBORS = "COMMON_NEIGHBORS"


@dataclass(frozen=True)
class Character:
    cell: str
    name: str
    profession: str


@dataclass(frozen=True)
class Region:
    kind: RegionType
    row: int | None = None
    column: str | None = None
    cells: tuple[str, ...] = ()


@dataclass(frozen=True)
class Clue:
    id: str
    kind: ClueType
    people: tuple[str, ...] = ()
    status: Verdict | None = None
    region: Region | None = None
    k: int | None = None
    odd: bool | None = None


@dataclass(frozen=True)
class PublicState:
    size: int
    characters: tuple[Character, ...]
    revealed_clues: tuple[Clue, ...]
    known_verdicts: tuple[tuple[str, Verdict], ...]


def validate_public_state(state: PublicState) -> tuple[str, ...]:
    """Validate snapshot shape and return unresolved cells in row-major order.

    This does not evaluate clue semantics or prove any verdict. Require tuple
    collections at the snapshot boundary instead of mutable outer lists.
    """
    if type(state) is not PublicState:
        raise TypeError("Expected PublicState, not a complete puzzle or engine")
    cells = ordered_cells(state.size)
    if not all(isinstance(values, tuple) for values in
               (state.characters, state.revealed_clues, state.known_verdicts)):
        raise PuzzleValidationError("Public snapshot collections must be tuples")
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
    clue_ids = set()
    for clue in state.revealed_clues:
        if not isinstance(clue, Clue) or not isinstance(clue.id, str) or not clue.id:
            raise PuzzleValidationError("Revealed clues must have nonempty string IDs")
        if clue.id in clue_ids:
            raise PuzzleValidationError(f"Duplicate revealed clue ID: {clue.id}")
        clue_ids.add(clue.id)
    return tuple(cell for cell in cells if cell not in known)
