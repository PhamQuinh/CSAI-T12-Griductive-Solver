"""Check public-boundary safety and timeout context, not unfinished algorithms."""

import json
import unittest

from griductive.agent.trace import (
    DeductionTrace, QueryCaller, QueryOutcome, RunOutcome, SatQuery,
)
from griductive.core.errors import SolverTimeoutError
from griductive.core.models import Character, Clue, ClueType, PublicState, Verdict
from griductive.game.models import SubmissionResult, SubmissionStatus
from griductive.sat.dpll import SolverStats


class SubmissionBoundaryTests(unittest.TestCase):
    def setUp(self):
        self.clue = Clue("clue_B1", ClueType.SAME, people=("B1", "C1"))
        self.query = SatQuery(QueryCaller.ENGINE, (-2,), QueryOutcome.UNSAT,
                              SolverStats(propagations=2))

    def test_accepted_result_preserves_proof_queries_and_new_public_clue(self):
        result = SubmissionResult(SubmissionStatus.ACCEPTED, (self.query,), self.clue)
        self.assertEqual(result.queries, (self.query,))
        self.assertIs(result.revealed_clue, self.clue)

    def test_nonaccepted_results_cannot_carry_hidden_clues(self):
        for status in (SubmissionStatus.NOT_PROVABLE, SubmissionStatus.CONTRADICTED,
                       SubmissionStatus.INCONSISTENT):
            with self.subTest(status=status):
                self.assertIsNone(SubmissionResult(status, (self.query,)).revealed_clue)
                with self.assertRaises(ValueError):
                    SubmissionResult(status, (self.query,), self.clue)

    def test_accepted_without_clue_is_invalid(self):
        with self.assertRaises(ValueError):
            SubmissionResult(SubmissionStatus.ACCEPTED, (self.query,))

    def test_result_cannot_misattribute_agent_queries_or_hide_timeout(self):
        wrong_caller = SatQuery(QueryCaller.AGENT, (), QueryOutcome.SAT, SolverStats())
        timeout = SatQuery(QueryCaller.ENGINE, (), QueryOutcome.TIMEOUT, SolverStats())
        for query in (wrong_caller, timeout):
            with self.subTest(query=query):
                with self.assertRaises(ValueError):
                    SubmissionResult(SubmissionStatus.NOT_PROVABLE, (query,))

    def test_malformed_boundary_types_are_rejected(self):
        with self.assertRaises(TypeError):
            SubmissionResult("ACCEPTED", (self.query,), self.clue)
        with self.assertRaises(TypeError):
            SubmissionResult(SubmissionStatus.NOT_PROVABLE, [self.query])
        with self.assertRaises(TypeError):
            SubmissionResult(SubmissionStatus.NOT_PROVABLE, (object(),))


class TimeoutContextTests(unittest.TestCase):
    def test_solver_can_still_raise_with_partial_stats_only(self):
        stats = SolverStats(decisions=2, runtime_seconds=0.01)
        error = SolverTimeoutError(stats)
        self.assertIs(error.stats, stats)
        self.assertEqual(error.queries, ())
        self.assertIsInstance(error, TimeoutError)

    def test_completed_and_timed_out_calls_survive_engine_phase_in_trace(self):
        agent_queries = (
            SatQuery(QueryCaller.AGENT, (), QueryOutcome.SAT, SolverStats()),
            SatQuery(QueryCaller.AGENT, (-2,), QueryOutcome.UNSAT, SolverStats()),
        )
        engine_done = SatQuery(QueryCaller.ENGINE, (), QueryOutcome.SAT, SolverStats())
        partial = SolverStats(decisions=3, propagations=4, runtime_seconds=0.02)
        original = SolverTimeoutError(partial)
        timed_out = SatQuery(QueryCaller.ENGINE, (-2,), QueryOutcome.TIMEOUT, original.stats)
        contextual = SolverTimeoutError(original.stats, queries=(engine_done, timed_out))

        cells = ("A1", "B1", "C1", "A2", "B2", "C2", "A3", "B3", "C3")
        names = ("Abel", "Bea", "Clara", "Derek", "Eliza", "Franz", "Grant", "Hannah", "Ivy")
        public = PublicState(3, tuple(Character(c, n, "Cook") for c, n in zip(cells, names)),
                             (), ())
        trace = DeductionTrace("timeout_contract", {c: i for i, c in enumerate(cells, 1)}, public)
        trace.final_queries = agent_queries + contextual.queries
        trace.outcome = RunOutcome.TIMEOUT
        data = json.loads(json.dumps(trace.to_dict()))

        self.assertIs(contextual.stats, partial)
        self.assertEqual(len(data["final_queries"]), 4)
        self.assertEqual(sum(q["outcome"] == "TIMEOUT" for q in data["final_queries"]), 1)
        self.assertEqual(data["final_queries"][-1]["caller"], "ENGINE")
        self.assertEqual(data["final_queries"][-1]["stats"]["propagations"], 4)
        self.assertEqual(data["steps"], [])
        self.assertEqual(data["outcome"], "TIMEOUT")


if __name__ == "__main__":
    unittest.main()
