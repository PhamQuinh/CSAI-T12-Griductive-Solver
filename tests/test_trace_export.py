"""Check the public trace wire format, including terminal timeout measurements."""

import json
import tempfile
import unittest
from pathlib import Path

from griductive.agent.trace import (
    DeductionStep, DeductionTrace, QueryCaller, QueryOutcome, RunOutcome,
    SatQuery, write_trace,
)
from griductive.core.models import Character, Clue, ClueType, PublicState, Verdict
from griductive.sat.dpll import SolverStats


class TraceExportTests(unittest.TestCase):
    def test_json_preserves_queries_public_reveals_and_timeout(self):
        clue_a = Clue("clue_A1", ClueType.FACT, people=("B1",), status=Verdict.CRIMINAL)
        clue_b = Clue("clue_B1", ClueType.SAME, people=("B1", "C1"))
        cells = [f"{col}{row}" for row in range(1, 4) for col in "ABC"]
        names = ["Abel", "Bea", "Clara", "Derek", "Eliza", "Franz", "Grant", "Hannah", "Ivy"]
        public = PublicState(3, tuple(Character(c, n, "Cook") for c, n in zip(cells, names)),
                             (clue_a,), (("A1", Verdict.INNOCENT),))
        initial_queries = (
            SatQuery(QueryCaller.AGENT, (), QueryOutcome.SAT, SolverStats(propagations=1)),
            SatQuery(QueryCaller.AGENT, (-2,), QueryOutcome.UNSAT, SolverStats(propagations=2)),
            SatQuery(QueryCaller.ENGINE, (-2,), QueryOutcome.UNSAT, SolverStats(propagations=2)),
        )
        trace = DeductionTrace("trace_wire_test", {c: i for i, c in enumerate(cells, 1)}, public)
        trace.steps.append(DeductionStep(1, ("clue_A1",), initial_queries,
                                        "B1", Verdict.CRIMINAL, clue_b))
        trace.final_queries = (SatQuery(QueryCaller.AGENT, (), QueryOutcome.TIMEOUT,
                                       SolverStats(decisions=3, runtime_seconds=0.01)),)
        trace.outcome = RunOutcome.TIMEOUT
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "trace.json"
            write_trace(trace, path)
            data = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(data["schema_version"], 1)
        self.assertEqual(data["initial_state"]["known_verdicts"], {"A1": "INNOCENT"})
        self.assertEqual(data["steps"][0]["queries"][0]["assumptions"], [])
        self.assertEqual(data["steps"][0]["queries"][2]["caller"], "ENGINE")
        self.assertEqual(data["steps"][0]["revealed_clue"]["people"], ["B1", "C1"])
        self.assertEqual(data["steps"][0]["revealed_clue_id"], "clue_B1")
        self.assertEqual(data["final_queries"][0]["stats"]["decisions"], 3)
        self.assertEqual(data["outcome"], "TIMEOUT")
        self.assertNotIn("hidden_status", json.dumps(data))
        self.assertNotIn("hidden_clue", json.dumps(data))
        self.assertEqual([c["id"] for c in data["initial_state"]["revealed_clues"]], ["clue_A1"])


if __name__ == "__main__":
    unittest.main()
