"""JSON loading and validation, including clue truth under the stored solution."""

from pathlib import Path
from .models import Puzzle


def load_puzzle(path: Path) -> Puzzle:
    raise NotImplementedError("Define JSON schema and validate the complete puzzle")
