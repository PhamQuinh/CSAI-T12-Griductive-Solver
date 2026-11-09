"""Direct clue evaluation independent of CNF encoding and the SAT solver."""

from __future__ import annotations

from collections.abc import Mapping

from griductive.core.errors import PuzzleValidationError
from griductive.core.models import Clue, ClueType, Verdict
from griductive.core.regions import resolve_region


def _validate_size(size: int) -> None:
    if isinstance(size, bool) or not isinstance(size, int) or not (1 <= size <= 26):
        raise PuzzleValidationError(f"Board size must be an integer from 1 to 26: {size!r}")


def evaluate_clue(clue: Clue, assignment: Mapping[str, bool], size: int) -> bool:
    """A complete assignment maps every cell to True (criminal) or False (innocent)."""
    _validate_size(size)
    if not isinstance(clue, Clue):
        raise PuzzleValidationError("Expected Clue instance")
    if not isinstance(clue.kind, ClueType):
        raise PuzzleValidationError(f"Invalid clue kind: {clue.kind!r}")
    if not isinstance(assignment, Mapping):
        raise TypeError(f"Expected assignment Mapping, got {type(assignment).__name__}")

    if clue.kind is ClueType.FACT:
        if len(clue.people) != 1 or clue.status not in (Verdict.CRIMINAL, Verdict.INNOCENT):
            raise PuzzleValidationError("FACT clue must define exactly one person and a determined status")
        if clue.region is not None or clue.k is not None or clue.odd is not None:
            raise PuzzleValidationError("FACT clue must not define region, k, or odd")
        cell = clue.people[0]
        if cell not in assignment:
            raise PuzzleValidationError(f"Cell {cell} missing in assignment")
        val = assignment[cell]
        if not isinstance(val, bool):
            raise PuzzleValidationError(f"Assignment for {cell} must be a boolean: {val!r}")
        return val == (clue.status is Verdict.CRIMINAL)

    if clue.kind in (ClueType.SAME, ClueType.DIFFERENT):
        if len(clue.people) != 2:
            raise PuzzleValidationError(f"{clue.kind.value} clue must define exactly two people")
        if clue.status is not None or clue.region is not None or clue.k is not None or clue.odd is not None:
            raise PuzzleValidationError(f"{clue.kind.value} clue must not define status, region, k, or odd")
        c1, c2 = clue.people
        if c1 == c2:
            raise PuzzleValidationError(f"{clue.kind.value} clue requires two distinct people")
        if c1 not in assignment or c2 not in assignment:
            raise PuzzleValidationError(f"Cells {c1}, {c2} must be in assignment")
        val1 = assignment[c1]
        val2 = assignment[c2]
        if not isinstance(val1, bool) or not isinstance(val2, bool):
            raise PuzzleValidationError(f"Assignments for {c1}, {c2} must be booleans")
        same = val1 == val2
        return same if clue.kind is ClueType.SAME else not same

    if clue.kind in (ClueType.EXACTLY, ClueType.AT_LEAST, ClueType.AT_MOST):
        if clue.region is None or clue.k is None or isinstance(clue.k, bool) or not isinstance(clue.k, int):
            raise PuzzleValidationError(f"{clue.kind.value} clue requires region and integer k")
        if len(clue.people) > 0 or clue.status is not None or clue.odd is not None:
            raise PuzzleValidationError(f"{clue.kind.value} clue must not define people, status, or odd")
        cells = resolve_region(clue.region, size)
        if not (0 <= clue.k <= len(cells)):
            raise PuzzleValidationError(
                f"k={clue.k} for {clue.kind.value} must be between 0 and {len(cells)}"
            )
        for c in cells:
            if c not in assignment:
                raise PuzzleValidationError(f"Cell {c} missing in assignment")
            if not isinstance(assignment[c], bool):
                raise PuzzleValidationError(f"Assignment for {c} must be a boolean")
        count = sum(assignment[c] for c in cells)
        if clue.kind is ClueType.EXACTLY:
            return count == clue.k
        if clue.kind is ClueType.AT_LEAST:
            return count >= clue.k
        return count <= clue.k

    if clue.kind is ClueType.PARITY:
        if clue.region is None or clue.odd is None or not isinstance(clue.odd, bool):
            raise PuzzleValidationError("PARITY clue requires region and boolean odd")
        if len(clue.people) > 0 or clue.status is not None or clue.k is not None:
            raise PuzzleValidationError("PARITY clue must not define people, status, or k")
        cells = resolve_region(clue.region, size)
        for c in cells:
            if c not in assignment:
                raise PuzzleValidationError(f"Cell {c} missing in assignment")
            if not isinstance(assignment[c], bool):
                raise PuzzleValidationError(f"Assignment for {c} must be a boolean")
        count = sum(assignment[c] for c in cells)
        return (count % 2 == 1) == clue.odd

    raise PuzzleValidationError(f"Unsupported clue kind: {clue.kind}")
