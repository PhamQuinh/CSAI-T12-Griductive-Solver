"""Independent test tools. Never import these from Source/ or use for benchmarks."""

import itertools
from time import perf_counter

from griductive.core.models import Character, PublicState
from griductive.core.variables import ordered_cells
from griductive.sat.dpll import SatResult, SolverStats


def public_state(size, known=(), *, reversed_characters=False):
    cells = ordered_cells(size)
    characters = tuple(Character(cell, f"Person {i}", "Cook") for i, cell in enumerate(cells))
    if reversed_characters:
        characters = characters[::-1]
    return PublicState(size, characters, (), tuple(known))


class ExhaustiveSatOracle:
    """Enumerate at most 12 variables for tests; this is not the required DPLL.

    Records the requested timeout for forwarding tests but does not implement a
    production deadline. DPLL counters remain zero instead of inventing costs
    for this unrelated algorithm. Never report these stats as experiment data.
    """

    def __init__(self):
        self.calls = []
        self.results = []

    def __call__(self, cnf, assumptions=(), *, timeout_seconds=None):
        if cnf.variable_count > 12:
            raise AssertionError("Test oracle limited to 12 variables")
        self.calls.append((cnf, assumptions, timeout_seconds))
        start = perf_counter()
        for bits in itertools.product((False, True), repeat=cnf.variable_count):
            assignment = dict(enumerate(bits, 1))

            def true(literal):
                value = assignment[abs(literal)]
                return value if literal > 0 else not value

            if all(true(lit) for lit in assumptions) and all(
                any(true(lit) for lit in clause) for clause in cnf.clauses
            ):
                result = SatResult(True, assignment, SolverStats(runtime_seconds=perf_counter() - start))
                break
        else:
            result = SatResult(False, None, SolverStats(runtime_seconds=perf_counter() - start))
        self.results.append(result)
        return result
