"""Trace structures to be exported by the controller after accepted reveals."""

from dataclasses import dataclass
from griductive.core.models import Verdict
from griductive.sat.dpll import SatResult


@dataclass(frozen=True)
class SatQuery:
    assumption: int | None
    result: SatResult


@dataclass(frozen=True)
class DeductionStep:
    step: int
    active_clue_ids: tuple[str, ...]
    queries: tuple[SatQuery, ...]
    cell: str
    verdict: Verdict
    revealed_clue_id: str
