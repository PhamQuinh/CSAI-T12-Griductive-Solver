"""Scripted PUBLIC snapshots for controller tests, not a production GameEngine."""

from griductive.agent.trace import QueryCaller, QueryOutcome, SatQuery
from griductive.core.models import Clue, ClueType, Region, RegionType, Verdict
from griductive.sat.dpll import SolverStats


def query(caller=QueryCaller.AGENT, assumptions=(), outcome=QueryOutcome.SAT):
    return SatQuery(caller, assumptions, outcome, SolverStats())


def fixture_clue(data):
    """Convert trusted fixture fields only; not the production loader/validator."""
    region = data.get("region")
    if region is not None:
        region = Region(RegionType(region["kind"]), row=region.get("row"),
                        column=region.get("column"), cells=tuple(region.get("cells", ())))
    return Clue(data["id"], ClueType(data["kind"]), tuple(data.get("people", ())),
                Verdict(data["status"]) if "status" in data else None,
                region, data.get("k"), data.get("odd"))


class ScriptedGame:
    """Only implements the three public methods, with predetermined responses.

    It does not verify proof or load hidden labels. Those production behaviors
    belong to Task D and must be tested separately with the real GameEngine.
    """

    def __init__(self, initial_state, submissions=()):
        self.initial_state = initial_state
        self.state = initial_state
        self.submissions = tuple(submissions)
        self.index = 0
        self.submit_calls = []
        self.restart_calls = 0
        self.restart_error = None

    def public_state(self):
        return self.state

    def submit(self, cell, verdict):
        self.submit_calls.append((cell, verdict))
        expected_cell, expected_verdict, after, result = self.submissions[self.index]
        self.index += 1
        if (cell, verdict) != (expected_cell, expected_verdict):
            raise AssertionError("Controller submitted the wrong scripted move")
        if isinstance(result, Exception):
            raise result
        self.state = after
        return result

    def restart(self):
        self.restart_calls += 1
        if self.restart_error is not None:
            raise self.restart_error
        self.state = self.initial_state
        self.index = 0
