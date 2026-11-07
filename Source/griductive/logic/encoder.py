"""Encode only revealed clues and known verdicts, never hidden puzzle data."""

from griductive.core.models import Clue, PublicState, Verdict
from .cnf import CNF


def encode_clues(
    clues: tuple[Clue, ...],
    size: int,
    known_verdicts: tuple[tuple[str, Verdict], ...] = (),
) -> CNF:
    """Reusable encoding; validate inputs and reserve size*size primary variables.

    Offline callers may supply the full clue set, never the hidden solution as
    known verdicts. The gameplay wrapper must only supply public information.
    """
    raise NotImplementedError("Implement shared clue encoding and parameter validation")


def encode_public_state(state: PublicState) -> CNF:
    """Use stable row-major IDs and separate auxiliary IDs from character IDs."""
    raise NotImplementedError("Implement core clue encodings and unit verdicts")
