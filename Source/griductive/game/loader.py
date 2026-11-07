"""JSON loading and validation, including clue truth under the stored solution."""

from pathlib import Path
from .models import Puzzle


def load_puzzle(path: Path) -> Puzzle:
    """Raise PuzzleValidationError for bad data; preserve standard file I/O errors.

    Read UTF-8 JSON strictly. Do not silently rename fields, repair coordinates,
    or accept incomplete boards. A failed load must not replace a running game.
    """
    raise NotImplementedError("Define JSON schema and validate the complete puzzle")
