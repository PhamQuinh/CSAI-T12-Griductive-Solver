"""Immutable public data shared by the engine, agent, and presentation layer."""

from dataclasses import dataclass
from enum import Enum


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
