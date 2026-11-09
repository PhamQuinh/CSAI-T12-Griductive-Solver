"""Resolve structured regions to distinct cells in row-major order."""

from __future__ import annotations

from .errors import PuzzleValidationError
from .models import Region, RegionType
from .variables import cell_to_variable


def _validate_size(size: int) -> None:
    if isinstance(size, bool) or not isinstance(size, int) or not (1 <= size <= 26):
        raise PuzzleValidationError(f"Board size must be an integer from 1 to 26: {size!r}")


def _get_neighbors(center: str, size: int) -> tuple[str, ...]:
    cell_to_variable(center, size)
    col = ord(center[0]) - ord('A')
    row = int(center[1:])
    neighbors: list[str] = []
    for r in range(max(1, row - 1), min(size, row + 1) + 1):
        for c in range(max(0, col - 1), min(size - 1, col + 1) + 1):
            cell = f"{chr(ord('A') + c)}{r}"
            if cell != center:
                neighbors.append(cell)
    return tuple(neighbors)


def resolve_region(region: Region, size: int) -> tuple[str, ...]:
    """Validate coordinates; neighbors include diagonals and exclude the center.

    Output cells are always returned as a tuple sorted in row-major order with
    no duplicates. Raises PuzzleValidationError on invalid arguments or out-of-bounds cells.
    """
    _validate_size(size)
    if not isinstance(region, Region):
        raise PuzzleValidationError("Expected Region instance")
    if not isinstance(region.kind, RegionType):
        raise PuzzleValidationError(f"Invalid region kind: {region.kind!r}")
    if not isinstance(region.cells, tuple):
        raise PuzzleValidationError(f"Region cells must be a tuple, got {type(region.cells).__name__}")

    if region.kind is RegionType.ROW:
        if region.column is not None or region.cells != ():
            raise PuzzleValidationError("ROW region must not define column or cells")
        if isinstance(region.row, bool) or not isinstance(region.row, int) or not (1 <= region.row <= size):
            raise PuzzleValidationError(f"ROW region row must be an integer between 1 and {size}")
        return tuple(f"{chr(ord('A') + c)}{region.row}" for c in range(size))

    if region.kind is RegionType.COLUMN:
        if region.row is not None or region.cells != ():
            raise PuzzleValidationError("COLUMN region must not define row or cells")
        if not isinstance(region.column, str) or len(region.column) != 1 or not ("A" <= region.column <= "Z"):
            raise PuzzleValidationError("COLUMN region column must be a single uppercase letter")
        col_idx = ord(region.column) - ord('A')
        if not (0 <= col_idx < size):
            raise PuzzleValidationError(
                f"COLUMN region column {region.column!r} is outside a {size}x{size} board"
            )
        return tuple(f"{region.column}{r}" for r in range(1, size + 1))

    if region.kind is RegionType.NEIGHBORS:
        if region.row is not None or region.column is not None:
            raise PuzzleValidationError("NEIGHBORS region must not define row or column")
        if len(region.cells) != 1:
            raise PuzzleValidationError("NEIGHBORS region must define exactly one center cell in cells")
        return _get_neighbors(region.cells[0], size)

    if region.kind is RegionType.EXPLICIT:
        if region.row is not None or region.column is not None:
            raise PuzzleValidationError("EXPLICIT region must not define row or column")
        if len(region.cells) == 0:
            raise PuzzleValidationError("EXPLICIT region cells must be a nonempty tuple")
        if len(set(region.cells)) != len(region.cells):
            raise PuzzleValidationError("EXPLICIT region contains duplicate cells")
        for cell in region.cells:
            cell_to_variable(cell, size)
        return tuple(sorted(region.cells, key=lambda c: cell_to_variable(c, size)))

    if region.kind is RegionType.COMMON_NEIGHBORS:
        if region.row is not None or region.column is not None:
            raise PuzzleValidationError("COMMON_NEIGHBORS region must not define row or column")
        if len(region.cells) != 2:
            raise PuzzleValidationError(
                "COMMON_NEIGHBORS region must define exactly two center cells in cells"
            )
        c1, c2 = region.cells
        if c1 == c2:
            raise PuzzleValidationError("COMMON_NEIGHBORS requires two distinct center cells")
        n1 = set(_get_neighbors(c1, size))
        n2 = set(_get_neighbors(c2, size))
        common = n1 & n2
        return tuple(sorted(common, key=lambda c: cell_to_variable(c, size)))

    raise PuzzleValidationError(f"Unsupported region kind: {region.kind}")
