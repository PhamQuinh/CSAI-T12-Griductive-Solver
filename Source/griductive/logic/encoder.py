"""Encode only revealed clues and known verdicts, never hidden puzzle data."""

from griductive.core.models import PublicState
from .cnf import CNF


def encode_public_state(state: PublicState) -> CNF:
    """Use stable row-major IDs and separate auxiliary IDs from character IDs."""
    raise NotImplementedError("Implement core clue encodings and unit verdicts")
