"""Encode only revealed clues and known verdicts, never hidden puzzle data."""

from __future__ import annotations

import itertools
import math

from griductive.core.errors import PuzzleValidationError
from griductive.core.models import (
    Clue,
    ClueType,
    PublicState,
    Verdict,
    validate_public_state,
)
from griductive.core.regions import resolve_region
from griductive.core.variables import cell_to_variable, ordered_cells

from .cnf import CNF, Clause, Literal

# Counting clues use the direct combinatorial encoding, whose size is a binomial
# coefficient (e.g. EXACTLY k=12 on 25 cells is ~9.7 million clauses). Refuse
# such clues explicitly instead of exhausting memory. Every clue in the project
# datasets (3x3, 4x4, optional 5x5 rows/columns/neighbourhoods) is far below it.
MAX_COMBINATORIAL_CLAUSES = 1_000_000


def _encode_xor_gate(x: Literal, y: Literal, z: Literal) -> tuple[Clause, ...]:
    """Encode Tseitin XOR gate z <-> (x XOR y) using four 3-CNF clauses."""
    return (
        (-x, -y, -z),
        (-x, y, z),
        (x, -y, z),
        (x, y, -z),
    )


def _encode_at_least(variables: tuple[int, ...], k: int) -> list[Clause]:
    """Combinatorial encoding for sum(variables) >= k."""
    n = len(variables)
    return [tuple(subset) for subset in itertools.combinations(variables, n - k + 1)]


def _encode_at_most(variables: tuple[int, ...], k: int) -> list[Clause]:
    """Combinatorial encoding for sum(variables) <= k."""
    return [
        tuple(-v for v in subset)
        for subset in itertools.combinations(variables, k + 1)
    ]


def _encode_single_clue(
    clue: Clue,
    size: int,
    next_aux: int,
) -> tuple[list[Clause], int]:
    """Validate and convert one structured Clue into CNF clauses, updating next_aux."""
    if not isinstance(clue, Clue):
        raise PuzzleValidationError("Expected Clue instance")
    if type(clue.id) is not str or not clue.id.strip():
        raise PuzzleValidationError("Clue id must be a nonempty string")
    if type(clue.kind) is not ClueType:
        raise PuzzleValidationError(f"{clue.id}: Invalid clue kind: {clue.kind!r}")
    if not isinstance(clue.people, tuple):
        raise PuzzleValidationError(f"{clue.id}: Clue people must be a tuple")

    if clue.kind is ClueType.FACT:
        if (
            len(clue.people) != 1
            or type(clue.status) is not Verdict
            or clue.status not in (Verdict.CRIMINAL, Verdict.INNOCENT)
        ):
            raise PuzzleValidationError(
                f"{clue.id}: FACT clue must define exactly one person and a determined Verdict status"
            )
        if clue.region is not None or clue.k is not None or clue.odd is not None:
            raise PuzzleValidationError(
                f"{clue.id}: FACT clue must not define region, k, or odd"
            )
        var = cell_to_variable(clue.people[0], size)
        literal = var if clue.status is Verdict.CRIMINAL else -var
        return [(literal,)], next_aux

    if clue.kind in (ClueType.SAME, ClueType.DIFFERENT):
        if len(clue.people) != 2:
            raise PuzzleValidationError(
                f"{clue.id}: {clue.kind.value} clue must define exactly two people"
            )
        if (
            clue.status is not None
            or clue.region is not None
            or clue.k is not None
            or clue.odd is not None
        ):
            raise PuzzleValidationError(
                f"{clue.id}: {clue.kind.value} clue must not define status, region, k, or odd"
            )
        c1, c2 = clue.people
        v1 = cell_to_variable(c1, size)
        v2 = cell_to_variable(c2, size)
        if c1 == c2:
            raise PuzzleValidationError(
                f"{clue.id}: {clue.kind.value} clue requires two distinct people"
            )
        if clue.kind is ClueType.SAME:
            return [(-v1, v2), (v1, -v2)], next_aux
        return [(v1, v2), (-v1, -v2)], next_aux

    if clue.kind in (ClueType.EXACTLY, ClueType.AT_LEAST, ClueType.AT_MOST):
        if clue.region is None or type(clue.k) is not int:
            raise PuzzleValidationError(
                f"{clue.id}: {clue.kind.value} clue requires region and integer k"
            )
        if len(clue.people) > 0 or clue.status is not None or clue.odd is not None:
            raise PuzzleValidationError(
                f"{clue.id}: {clue.kind.value} clue must not define people, status, or odd"
            )
        cells = resolve_region(clue.region, size)
        if not (0 <= clue.k <= len(cells)):
            raise PuzzleValidationError(
                f"{clue.id}: k={clue.k} for {clue.kind.value} must be between 0 and {len(cells)}"
            )
        region_vars = tuple(cell_to_variable(c, size) for c in cells)
        n_vars = len(region_vars)
        if clue.kind is ClueType.AT_LEAST:
            needed = math.comb(n_vars, n_vars - clue.k + 1)
        elif clue.kind is ClueType.AT_MOST:
            needed = math.comb(n_vars, clue.k + 1)
        else:
            needed = (
                math.comb(n_vars, n_vars - clue.k + 1) + math.comb(n_vars, clue.k + 1)
            )
        if needed > MAX_COMBINATORIAL_CLAUSES:
            raise PuzzleValidationError(
                f"{clue.id}: {clue.kind.value} with k={clue.k} on {n_vars} cells needs "
                f"{needed} clauses, above the combinatorial-encoding limit "
                f"{MAX_COMBINATORIAL_CLAUSES}"
            )
        if clue.kind is ClueType.AT_LEAST:
            return _encode_at_least(region_vars, clue.k), next_aux
        if clue.kind is ClueType.AT_MOST:
            return _encode_at_most(region_vars, clue.k), next_aux
        return (
            _encode_at_least(region_vars, clue.k)
            + _encode_at_most(region_vars, clue.k)
        ), next_aux

    if clue.kind is ClueType.PARITY:
        if clue.region is None or type(clue.odd) is not bool:
            raise PuzzleValidationError(
                f"{clue.id}: PARITY clue requires region and boolean odd"
            )
        if len(clue.people) > 0 or clue.status is not None or clue.k is not None:
            raise PuzzleValidationError(
                f"{clue.id}: PARITY clue must not define people, status, or k"
            )
        cells = resolve_region(clue.region, size)
        region_vars = tuple(cell_to_variable(c, size) for c in cells)
        n = len(region_vars)
        if n == 0:
            return ([()] if clue.odd else []), next_aux
        if n == 1:
            v1 = region_vars[0]
            return [(v1,) if clue.odd else (-v1,)], next_aux

        clauses: list[Clause] = []
        acc = region_vars[0]
        for v in region_vars[1:-1]:
            aux = next_aux
            next_aux += 1
            clauses.extend(_encode_xor_gate(acc, v, aux))
            acc = aux
        last = region_vars[-1]
        if clue.odd:
            clauses.append((acc, last))
            clauses.append((-acc, -last))
        else:
            clauses.append((-acc, last))
            clauses.append((acc, -last))
        return clauses, next_aux

    raise PuzzleValidationError(f"{clue.id}: Unsupported clue kind: {clue.kind}")


def encode_clues(
    clues: tuple[Clue, ...],
    size: int,
    known_verdicts: tuple[tuple[str, Verdict], ...] = (),
) -> CNF:
    """Reusable encoding; validate inputs and reserve size*size primary variables.

    Offline callers may supply the full clue set, never the hidden solution as
    known verdicts. The gameplay wrapper must only supply public information.
    """
    ordered_cells(size)
    if not isinstance(clues, tuple):
        raise PuzzleValidationError("Clues must be a tuple")
    if not isinstance(known_verdicts, tuple):
        raise PuzzleValidationError("Known verdicts must be a tuple")

    clauses: list[Clause] = []
    seen_cells: set[str] = set()
    for item in known_verdicts:
        if not isinstance(item, tuple) or len(item) != 2:
            raise PuzzleValidationError("Known verdicts must be (cell, Verdict) pairs")
        cell, verdict = item
        var = cell_to_variable(cell, size)
        if cell in seen_cells:
            raise PuzzleValidationError(f"Duplicate known verdict for {cell}")
        if type(verdict) is not Verdict or verdict is Verdict.UNKNOWN:
            raise PuzzleValidationError(f"Known verdict for {cell} must be determined")
        seen_cells.add(cell)
        clauses.append((var,) if verdict is Verdict.CRIMINAL else (-var,))

    primary_count = size * size
    next_aux = primary_count + 1
    seen_clue_ids: set[str] = set()
    for clue in clues:
        if not isinstance(clue, Clue) or type(clue.id) is not str or not clue.id.strip():
            raise PuzzleValidationError("Clues must be Clue instances with nonempty string IDs")
        if clue.id in seen_clue_ids:
            raise PuzzleValidationError(f"Duplicate clue ID: {clue.id}")
        seen_clue_ids.add(clue.id)
        clue_clauses, next_aux = _encode_single_clue(clue, size, next_aux)
        clauses.extend(clue_clauses)

    auxiliary_count = next_aux - (primary_count + 1)
    return CNF(
        clauses=tuple(clauses),
        primary_count=primary_count,
        auxiliary_count=auxiliary_count,
    )


def encode_public_state(state: PublicState) -> CNF:
    """Use core.variables IDs; separate auxiliary IDs from character IDs."""
    validate_public_state(state)
    return encode_clues(state.revealed_clues, state.size, state.known_verdicts)
