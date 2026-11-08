"""JSON loading and validation, including clue truth under the stored solution."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from griductive.core.errors import PuzzleValidationError
from griductive.core.models import Character, Clue, ClueType, Region, RegionType, Verdict
from griductive.core.regions import resolve_region
from griductive.core.variables import cell_to_variable, ordered_cells
from griductive.logic.semantics import evaluate_clue

from .models import Card, Puzzle


def _parse_region(raw: Any, size: int) -> Region:
    if not isinstance(raw, dict):
        raise PuzzleValidationError("Region must be a JSON object")
    allowed_keys = {"kind", "row", "column", "cells"}
    if not set(raw.keys()).issubset(allowed_keys):
        raise PuzzleValidationError(f"Unexpected keys in region: {set(raw.keys()) - allowed_keys}")
    kind_str = raw.get("kind")
    try:
        kind = RegionType(kind_str)
    except (ValueError, TypeError) as err:
        raise PuzzleValidationError(f"Invalid region kind: {kind_str!r}") from err

    row = raw.get("row")
    column = raw.get("column")
    cells_raw = raw.get("cells", ())
    if not isinstance(cells_raw, (list, tuple)):
        raise PuzzleValidationError("Region cells must be a list or tuple")
    cells = tuple(cells_raw)

    region = Region(kind=kind, row=row, column=column, cells=cells)
    # Validate structure and coordinates by resolving against board size
    resolve_region(region, size)
    return region


def _parse_clue(raw: Any, size: int) -> Clue:
    if not isinstance(raw, dict):
        raise PuzzleValidationError("Clue must be a JSON object")
    allowed_keys = {"id", "kind", "people", "status", "region", "k", "odd"}
    if not set(raw.keys()).issubset(allowed_keys):
        raise PuzzleValidationError(f"Unexpected keys in clue: {set(raw.keys()) - allowed_keys}")

    clue_id = raw.get("id")
    if not isinstance(clue_id, str) or not clue_id.strip():
        raise PuzzleValidationError("Clue id must be a nonempty string")

    kind_str = raw.get("kind")
    try:
        kind = ClueType(kind_str)
    except (ValueError, TypeError) as err:
        raise PuzzleValidationError(f"Invalid clue kind: {kind_str!r}") from err

    people_raw = raw.get("people", ())
    if not isinstance(people_raw, (list, tuple)):
        raise PuzzleValidationError("Clue people must be a list or tuple")
    for p in people_raw:
        cell_to_variable(p, size)
    people = tuple(people_raw)

    status_str = raw.get("status")
    status: Verdict | None = None
    if status_str is not None:
        if status_str not in ("CRIMINAL", "INNOCENT"):
            raise PuzzleValidationError(f"Invalid clue status: {status_str!r}")
        status = Verdict(status_str)

    region_raw = raw.get("region")
    region: Region | None = None
    if region_raw is not None:
        region = _parse_region(region_raw, size)

    k = raw.get("k")
    if isinstance(k, bool):
        raise PuzzleValidationError(f"Clue k must be an integer, not a boolean: {k!r}")
    if k is not None and not isinstance(k, int):
        raise PuzzleValidationError(f"Clue k must be an integer: {k!r}")

    odd = raw.get("odd")
    if odd is not None and not isinstance(odd, bool):
        raise PuzzleValidationError(f"Clue odd must be a boolean: {odd!r}")

    return Clue(
        id=clue_id,
        kind=kind,
        people=people,
        status=status,
        region=region,
        k=k,
        odd=odd,
    )


def load_puzzle(path: Path | str) -> Puzzle:
    """Raise PuzzleValidationError for bad data; preserve standard file I/O errors.

    Read UTF-8 JSON strictly. Do not silently rename fields, repair coordinates,
    or accept incomplete boards. A failed load must not replace a running game.
    """
    if not isinstance(path, (Path, str)):
        raise TypeError(f"path must be a Path or str, got {type(path).__name__}")
    path_obj = Path(path)
    text = path_obj.read_text(encoding="utf-8")
    try:
        raw = json.loads(text)
    except json.JSONDecodeError as err:
        raise PuzzleValidationError(f"Malformed JSON: {err}") from err

    if not isinstance(raw, dict):
        raise PuzzleValidationError("Root JSON must be an object")

    expected_keys = {"id", "size", "cards", "initially_revealed"}
    if set(raw.keys()) != expected_keys:
        raise PuzzleValidationError(
            f"Expected root keys {expected_keys}, found {set(raw.keys())}"
        )

    puzzle_id = raw["id"]
    if not isinstance(puzzle_id, str) or not puzzle_id.strip():
        raise PuzzleValidationError("Puzzle id must be a nonempty string")

    size = raw["size"]
    if isinstance(size, bool) or not isinstance(size, int) or not (1 <= size <= 26):
        raise PuzzleValidationError(f"Board size must be an integer from 1 to 26: {size!r}")

    cards_raw = raw["cards"]
    if not isinstance(cards_raw, list) or len(cards_raw) != size * size:
        raise PuzzleValidationError(
            f"Puzzle must define exactly {size * size} cards, found {len(cards_raw) if isinstance(cards_raw, list) else type(cards_raw)}"
        )

    initially_revealed_raw = raw["initially_revealed"]
    if not isinstance(initially_revealed_raw, list) or len(initially_revealed_raw) == 0:
        raise PuzzleValidationError("initially_revealed must be a nonempty list")
    if len(set(initially_revealed_raw)) != len(initially_revealed_raw):
        raise PuzzleValidationError("initially_revealed must not contain duplicates")
    for cell in initially_revealed_raw:
        cell_to_variable(cell, size)

    expected_cells = ordered_cells(size)
    cards: list[Card] = []
    names: list[str] = []
    clue_ids: set[str] = set()

    for idx, card_raw in enumerate(cards_raw):
        if not isinstance(card_raw, dict):
            raise PuzzleValidationError(f"Card at index {idx} must be an object")
        card_keys = {"character", "hidden_status", "hidden_clue"}
        if set(card_raw.keys()) != card_keys:
            raise PuzzleValidationError(f"Card at index {idx} has invalid keys: {set(card_raw.keys())}")

        char_raw = card_raw["character"]
        if not isinstance(char_raw, dict):
            raise PuzzleValidationError(f"Character at index {idx} must be an object")
        char_keys = {"cell", "name", "profession"}
        if set(char_raw.keys()) != char_keys:
            raise PuzzleValidationError(f"Character at index {idx} has invalid keys: {set(char_raw.keys())}")

        cell = char_raw["cell"]
        if cell != expected_cells[idx]:
            raise PuzzleValidationError(
                f"Card at index {idx} must correspond to cell {expected_cells[idx]}, found {cell!r}"
            )
        name = char_raw["name"]
        if not isinstance(name, str) or not name.strip():
            raise PuzzleValidationError(f"Invalid character name at index {idx}")
        profession = char_raw["profession"]
        if not isinstance(profession, str) or not profession.strip():
            raise PuzzleValidationError(f"Invalid character profession at index {idx}")
        character = Character(cell=cell, name=name, profession=profession)
        names.append(name)

        status_str = card_raw["hidden_status"]
        if status_str not in ("CRIMINAL", "INNOCENT"):
            raise PuzzleValidationError(
                f"Hidden status at {cell} must be CRIMINAL or INNOCENT, found {status_str!r}"
            )
        hidden_status = Verdict(status_str)

        hidden_clue = _parse_clue(card_raw["hidden_clue"], size)
        if hidden_clue.id in clue_ids:
            raise PuzzleValidationError(f"Duplicate clue id {hidden_clue.id!r}")
        clue_ids.add(hidden_clue.id)

        cards.append(Card(character=character, hidden_status=hidden_status, hidden_clue=hidden_clue))

    if len(set(names)) != len(names):
        raise PuzzleValidationError("Character names must be unique across the board")
    if names != sorted(names):
        raise PuzzleValidationError("Character names must be sorted alphabetically in row-major order")

    # Clue truth verification under stored solution
    assignment = {card.character.cell: (card.hidden_status is Verdict.CRIMINAL) for card in cards}
    for card in cards:
        if not evaluate_clue(card.hidden_clue, assignment, size):
            raise PuzzleValidationError(
                f"Clue {card.hidden_clue.id} is false under the hidden solution"
            )

    return Puzzle(
        id=puzzle_id,
        size=size,
        cards=tuple(cards),
        initially_revealed=tuple(initially_revealed_raw),
    )
