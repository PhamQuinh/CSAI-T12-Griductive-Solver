"""Direct clue evaluation independent of CNF encoding and the SAT solver."""

from __future__ import annotations

from collections.abc import Mapping

from griductive.core.errors import PuzzleValidationError
from griductive.core.models import Clue, ClueType, Verdict
from griductive.core.regions import resolve_region
from griductive.core.variables import cell_to_variable, ordered_cells


def _validate_complete_assignment(assignment: Mapping[str, bool], size: int) -> None:
    if not isinstance(assignment, Mapping):
        raise TypeError(f"Expected assignment Mapping, got {type(assignment).__name__}")
    cells = ordered_cells(size)
    if set(assignment.keys()) != set(cells) or len(assignment) != len(cells):
        raise PuzzleValidationError(
            f"Assignment must cover all {len(cells)} board cells for a {size}x{size} board"
        )
    for cell in cells:
        val = assignment[cell]
        if type(val) is not bool:
            raise PuzzleValidationError(f"Assignment for {cell} must be a boolean: {val!r}")


def evaluate_clue(clue: Clue, assignment: Mapping[str, bool], size: int) -> bool:
    """A complete assignment maps every cell to True (criminal) or False (innocent)."""
    ordered_cells(size)
    if not isinstance(clue, Clue):
        raise PuzzleValidationError("Expected Clue instance")
    if type(clue.id) is not str or not clue.id.strip():
        raise PuzzleValidationError("Clue id must be a nonempty string")
    if type(clue.kind) is not ClueType:
        raise PuzzleValidationError(f"{clue.id}: Invalid clue kind: {clue.kind!r}")
    if not isinstance(clue.people, tuple):
        raise PuzzleValidationError(f"{clue.id}: Clue people must be a tuple")
    if not isinstance(assignment, Mapping):
        raise TypeError(f"Expected assignment Mapping, got {type(assignment).__name__}")

    if clue.kind is ClueType.FACT:
        if (
            len(clue.people) != 1
            or type(clue.status) is not Verdict
            or clue.status not in (Verdict.CRIMINAL, Verdict.INNOCENT)
        ):
            raise PuzzleValidationError(
                f"{clue.id}: FACT clue must define exactly one person and a determined Verdict status"
            )
        if clue.region is not None or clue.k is not None or clue.odd is not None:
            raise PuzzleValidationError(f"{clue.id}: FACT clue must not define region, k, or odd")
        cell = clue.people[0]
        cell_to_variable(cell, size)
        _validate_complete_assignment(assignment, size)
        return assignment[cell] == (clue.status is Verdict.CRIMINAL)

    if clue.kind in (ClueType.SAME, ClueType.DIFFERENT):
        if len(clue.people) != 2:
            raise PuzzleValidationError(
                f"{clue.id}: {clue.kind.value} clue must define exactly two people"
            )
        if clue.status is not None or clue.region is not None or clue.k is not None or clue.odd is not None:
            raise PuzzleValidationError(
                f"{clue.id}: {clue.kind.value} clue must not define status, region, k, or odd"
            )
        c1, c2 = clue.people
        cell_to_variable(c1, size)
        cell_to_variable(c2, size)
        if c1 == c2:
            raise PuzzleValidationError(
                f"{clue.id}: {clue.kind.value} clue requires two distinct people"
            )
        _validate_complete_assignment(assignment, size)
        same = assignment[c1] == assignment[c2]
        return same if clue.kind is ClueType.SAME else not same

    if clue.kind in (ClueType.EXACTLY, ClueType.AT_LEAST, ClueType.AT_MOST):
        if clue.region is None or type(clue.k) is not int:
            raise PuzzleValidationError(
                f"{clue.id}: {clue.kind.value} clue requires region and integer k"
            )
        if len(clue.people) > 0 or clue.status is not None or clue.odd is not None:
            raise PuzzleValidationError(
                f"{clue.id}: {clue.kind.value} clue must not define people, status, or odd"
            )
        cells = resolve_region(clue.region, size)
        if not (0 <= clue.k <= len(cells)):
            raise PuzzleValidationError(
                f"{clue.id}: k={clue.k} for {clue.kind.value} must be between 0 and {len(cells)}"
            )
        _validate_complete_assignment(assignment, size)
        count = sum(assignment[c] for c in cells)
        if clue.kind is ClueType.EXACTLY:
            return count == clue.k
        if clue.kind is ClueType.AT_LEAST:
            return count >= clue.k
        return count <= clue.k

    if clue.kind is ClueType.PARITY:
        if clue.region is None or type(clue.odd) is not bool:
            raise PuzzleValidationError(f"{clue.id}: PARITY clue requires region and boolean odd")
        if len(clue.people) > 0 or clue.status is not None or clue.k is not None:
            raise PuzzleValidationError(
                f"{clue.id}: PARITY clue must not define people, status, or k"
            )
        cells = resolve_region(clue.region, size)
        _validate_complete_assignment(assignment, size)
        count = sum(assignment[c] for c in cells)
        return (count % 2 == 1) == clue.odd

    raise PuzzleValidationError(f"{clue.id}: Unsupported clue kind: {clue.kind}")
