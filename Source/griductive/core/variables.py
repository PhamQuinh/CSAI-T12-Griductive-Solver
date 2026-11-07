"""Canonical row-major mapping shared by the encoder, agent, and validation.

    A1 B1 C1       1 2 3
    A2 B2 C2  ->   4 5 6
    A3 B3 C3       7 8 9

Cells use one uppercase column letter and a positive row without leading zeros.
The helpers support sizes 1..26; project experiments focus on sizes 3, 4, and 5.
Only primary variables are mapped back to cells, never negative literals or
auxiliary IDs. No names, occupations, statuses, or clues affect this mapping.
"""

import re

from .errors import PuzzleValidationError


def _validate_size(size: int) -> None:
    if type(size) is not int or not 1 <= size <= 26:
        raise PuzzleValidationError("Board size must be an integer from 1 to 26")


def ordered_cells(size: int) -> tuple[str, ...]:
    """Return every cell in row-major order, independent of input ordering."""
    _validate_size(size)
    return tuple(
        f"{chr(ord('A') + column)}{row}"
        for row in range(1, size + 1)
        for column in range(size)
    )


def cell_to_variable(cell: str, size: int) -> int:
    """Return a positive primary-variable ID; reject malformed/out-of-board cells."""
    _validate_size(size)
    if not isinstance(cell, str) or not re.fullmatch(r"[A-Z][1-9][0-9]*", cell):
        raise PuzzleValidationError(f"Invalid cell identifier: {cell!r}")
    column = ord(cell[0]) - ord('A') + 1
    # Compare canonical decimal text first to avoid converting arbitrarily huge
    # row strings to an integer. A board with size <=26 has at most two digits.
    row_text = cell[1:]
    if len(row_text) > len(str(size)):
        raise PuzzleValidationError(f"Cell {cell!r} is outside a {size}x{size} board")
    row = int(row_text)
    if column > size or row > size:
        raise PuzzleValidationError(f"Cell {cell!r} is outside a {size}x{size} board")
    return (row - 1) * size + column


def variable_to_cell(variable: int, size: int) -> str:
    """Resolve IDs 1..size*size only; literals and auxiliary IDs are invalid."""
    _validate_size(size)
    if type(variable) is not int or not 1 <= variable <= size * size:
        raise PuzzleValidationError(
            f"Primary variable must be an integer from 1 to {size * size}: {variable!r}"
        )
    row, column = divmod(variable - 1, size)
    return f"{chr(ord('A') + column)}{row + 1}"
