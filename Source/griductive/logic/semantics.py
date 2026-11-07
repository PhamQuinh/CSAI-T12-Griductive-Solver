"""Direct clue evaluation independent of CNF encoding and the SAT solver."""

from collections.abc import Mapping
from griductive.core.models import Clue


def evaluate_clue(clue: Clue, assignment: Mapping[str, bool], size: int) -> bool:
    """A complete assignment maps every cell to True (criminal) or False (innocent)."""
    raise NotImplementedError("Evaluate each clue template directly")
