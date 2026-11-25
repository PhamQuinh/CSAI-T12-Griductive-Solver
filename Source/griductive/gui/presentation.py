"""Public snapshot projections and English clue text; no game/solver access."""

from dataclasses import dataclass

from griductive.core.models import (
    Clue, ClueType, PublicState, Region, RegionType, Verdict, validate_public_state,
)
from griductive.core.regions import resolve_region
from griductive.core.variables import ordered_cells


@dataclass(frozen=True)
class CardView:
    cell: str
    name: str
    profession: str
    verdict: Verdict

    @property
    def card_state(self) -> str:
        return "Face down" if self.verdict is Verdict.UNKNOWN else "Revealed"

    @property
    def text(self) -> str:
        return (f"{self.cell} · {self.card_state}\n{self.name}\n"
                f"{self.profession}\n{self.verdict.value}")


def board_cards(state: PublicState) -> tuple[CardView, ...]:
    """Use known verdicts only, even when a revealed clue implies another one."""
    validate_public_state(state)
    characters = {person.cell: person for person in state.characters}
    known = dict(state.known_verdicts)
    return tuple(CardView(cell, characters[cell].name, characters[cell].profession,
                          known.get(cell, Verdict.UNKNOWN))
                 for cell in ordered_cells(state.size))


def revealed_card_clues(state: PublicState) -> dict[str, Clue]:
    """Pair Engine's ordered public reveals; never infer ownership from clue IDs."""
    validate_public_state(state)
    if len(state.known_verdicts) != len(state.revealed_clues):
        return {}
    return {cell: clue for (cell, _verdict), clue in
            zip(state.known_verdicts, state.revealed_clues)}


def clue_cells(clue: Clue, size: int) -> tuple[str, ...]:
    if clue.kind in (ClueType.FACT, ClueType.SAME, ClueType.DIFFERENT):
        return clue.people
    if clue.region is None:
        raise ValueError("A counting clue must define a region")
    return resolve_region(clue.region, size)


def region_text(region: Region) -> str:
    if region.kind is RegionType.ROW:
        return f"row {region.row}"
    if region.kind is RegionType.COLUMN:
        return f"column {region.column}"
    if region.kind is RegionType.NEIGHBORS:
        return f"the neighbors of {region.cells[0]} (including diagonals, excluding the center)"
    if region.kind is RegionType.COMMON_NEIGHBORS:
        return (f"the common neighbors of {region.cells[0]} and {region.cells[1]} "
                "(including diagonals, excluding both centers)")
    if region.kind is RegionType.EXPLICIT:
        return "the cells " + ", ".join(region.cells)
    raise ValueError("Unsupported region kind")


def format_clue(clue: Clue, state: PublicState) -> str:
    """Format public data without inferring a clue's owner from its ID."""
    names = {person.cell: person.name for person in state.characters}

    def person(cell: str) -> str:
        return f"{names[cell]} at {cell}"

    if clue.kind is ClueType.FACT:
        if clue.status not in (Verdict.CRIMINAL, Verdict.INNOCENT):
            raise ValueError("A fact must have a determined verdict")
        return f"{person(clue.people[0])} is {clue.status.value.title()}."
    if clue.kind in (ClueType.SAME, ClueType.DIFFERENT):
        relation = "the same" if clue.kind is ClueType.SAME else "different"
        return f"{person(clue.people[0])} and {person(clue.people[1])} have {relation} verdicts."
    if clue.region is None:
        raise ValueError("A counting clue must define a region")
    region = region_text(clue.region)
    if clue.kind is ClueType.PARITY:
        parity = "odd" if clue.odd else "even"
        return f"The number of Criminals in {region} is {parity}."
    prefix = {ClueType.EXACTLY: "Exactly", ClueType.AT_LEAST: "At least",
              ClueType.AT_MOST: "At most"}[clue.kind]
    noun = "Criminal" if clue.k == 1 else "Criminals"
    return f"{prefix} {clue.k} {noun} in {region}."
