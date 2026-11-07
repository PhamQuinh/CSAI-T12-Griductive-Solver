"""Offline check over the complete clue set; never force the hidden solution."""

from enum import Enum
from .cnf import CNF


class Uniqueness(str, Enum):
    NO_SOLUTION = "NO_SOLUTION"
    UNIQUE = "UNIQUE"
    MULTIPLE = "MULTIPLE"


def check_uniqueness(full_clue_cnf: CNF) -> Uniqueness:
    """Find a model and block its primary-variable assignment only, then solve again."""
    raise NotImplementedError("Implement two SAT calls with a primary blocking clause")
