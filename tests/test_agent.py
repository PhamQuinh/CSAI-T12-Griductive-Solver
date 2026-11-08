"""Task A tests with injected CNF and an independent, test-only SAT oracle."""

import json
import unittest
from copy import deepcopy
from dataclasses import replace
from pathlib import Path
from unittest.mock import Mock, patch

from griductive.agent.solver import LogicAgent, MoveStatus
from griductive.agent.trace import QueryCaller, QueryOutcome, SatQuery
from griductive.core.errors import PuzzleValidationError, SolverTimeoutError
from griductive.core.models import Character, Verdict
from griductive.logic.cnf import CNF
from griductive.sat.dpll import SatResult, SolverStats

from support_agent import ExhaustiveSatOracle, public_state


class AgentClassificationTests(unittest.TestCase):
    def make_agent(self, cnf, **kwargs):
        encoder = Mock(return_value=cnf)
        solver = ExhaustiveSatOracle()
        return LogicAgent(encoder=encoder, sat_solver=solver, **kwargs), encoder, solver

    def test_forced_criminal_innocent_and_unknown_all_returned(self):
        cnf = CNF(((1,), (-2,), (3, 4)), 4)
        agent, encoder, solver = self.make_agent(cnf)
        state = public_state(2)
        result = agent.classify(state)
        self.assertTrue(result.consistent)
        self.assertEqual(result.verdicts, (
            ("A1", Verdict.CRIMINAL), ("B1", Verdict.INNOCENT),
            ("A2", Verdict.UNKNOWN), ("B2", Verdict.UNKNOWN),
        ))
        encoder.assert_called_once_with(state)
        self.assertEqual(len(solver.calls), 9)
        self.assertEqual([q.assumptions for q in result.queries],
                         [(), (-1,), (1,), (-2,), (2,), (-3,), (3,), (-4,), (4,)])
        # First SAT model makes A2 innocent, but another model makes it criminal.
        # Agent must not infer a verdict from that first model.
        self.assertFalse(solver.results[0].assignment[3])
        self.assertEqual(dict(result.verdicts)["A2"], Verdict.UNKNOWN)

    def test_initial_shared_puzzle_agrees_with_acceptance_reference(self):
        root = Path(__file__).resolve().parents[1]
        expected = json.loads((root / "tests/fixtures/demo_3x3_chain_expected.json").read_text(encoding="utf-8"))
        cnf = CNF(tuple(tuple(c) for c in expected["initial_cnf_reference"]), 9)
        agent, encoder, solver = self.make_agent(cnf)
        state = public_state(3, (("A1", Verdict.INNOCENT),))
        result = agent.classify(state)
        self.assertEqual({c: v.value for c, v in result.verdicts}, expected["initial_classification"])
        self.assertEqual(len(solver.calls), 17)
        self.assertNotIn("A1", dict(result.verdicts))
        encoder.assert_called_once_with(state)

    def test_inconsistent_kb_stops_before_any_polarity_queries(self):
        agent, _, solver = self.make_agent(CNF(((1,), (-1,)), 4))
        result = agent.classify(public_state(2))
        self.assertFalse(result.consistent)
        self.assertEqual(result.verdicts, ())
        self.assertEqual(len(solver.calls), 1)
        self.assertEqual(result.queries[0].assumptions, ())
        self.assertIs(result.queries[0].outcome, QueryOutcome.UNSAT)

    def test_auxiliary_variables_can_prove_primary_but_are_not_classified(self):
        # Eliminating auxiliary 5 gives A1: if A1 were false, both 5 and -5
        # would be required. No primary unit clause gives the answer directly.
        agent, _, solver = self.make_agent(CNF(((1, 5), (1, -5)), 4, 1))
        result = agent.classify(public_state(2))
        self.assertEqual(result.verdicts, (
            ("A1", Verdict.CRIMINAL), ("B1", Verdict.UNKNOWN),
            ("A2", Verdict.UNKNOWN), ("B2", Verdict.UNKNOWN),
        ))
        self.assertTrue(all(abs(a) <= 4 for _, assumptions, _ in solver.calls for a in assumptions))

    def test_public_state_and_cnf_unchanged_and_history_is_per_invocation(self):
        state = public_state(2, (("A1", Verdict.INNOCENT),), reversed_characters=True)
        cnf = CNF(((-1,), (2,)), 4)
        state_before, cnf_before = deepcopy(state), deepcopy(cnf)
        agent, encoder, solver = self.make_agent(cnf)
        first = agent.classify(state)
        second = agent.classify(state)
        self.assertEqual(first.verdicts, second.verdicts)
        self.assertEqual(len(first.queries), 7)
        self.assertEqual(len(second.queries), 7)
        self.assertEqual(encoder.call_count, 2)
        self.assertEqual(state, state_before)
        self.assertEqual(cnf, cnf_before)
        self.assertTrue(all(actual_cnf is cnf for actual_cnf, _, _ in solver.calls))

    def test_engine_caller_and_per_call_timeout_are_forwarded(self):
        agent, _, solver = self.make_agent(CNF((), 1), sat_timeout_seconds=0.5)
        result = agent.classify(public_state(1), caller=QueryCaller.ENGINE)
        self.assertTrue(all(q.caller is QueryCaller.ENGINE for q in result.queries))
        self.assertTrue(all(timeout == 0.5 for _, _, timeout in solver.calls))
        for query, sat_result in zip(result.queries, solver.results):
            self.assertIs(query.stats, sat_result.stats)

    def test_default_dependencies_use_project_entry_points_not_test_fallbacks(self):
        oracle = ExhaustiveSatOracle()
        with patch("griductive.agent.solver.encode_public_state", return_value=CNF((), 1)) as encoder:
            with patch("griductive.agent.solver.solve", side_effect=oracle) as solver:
                result = LogicAgent().classify(public_state(1))
        self.assertEqual(result.verdicts, (("A1", Verdict.UNKNOWN),))
        self.assertEqual(encoder.call_count, 1)
        self.assertEqual(solver.call_count, 3)


class AgentMoveTests(unittest.TestCase):
    def test_selects_first_forced_cell_in_row_major_not_input_order(self):
        encoder = Mock(return_value=CNF(((3,), (-4,)), 4))
        solver = ExhaustiveSatOracle()
        decision = LogicAgent(encoder=encoder, sat_solver=solver).next_move(
            public_state(2, reversed_characters=True)
        )
        self.assertIs(decision.status, MoveStatus.FORCED)
        self.assertEqual((decision.cell, decision.verdict), ("A2", Verdict.CRIMINAL))
        self.assertEqual(len(decision.queries), 9)
        self.assertEqual(len(solver.calls), 9)  # No second classify or SAT replay.
        self.assertEqual(encoder.call_count, 1)

    def test_stuck_is_distinct_from_inconsistent(self):
        for cnf, status, calls in ((CNF((), 1), MoveStatus.STUCK, 3),
                                   (CNF(((),), 1), MoveStatus.INCONSISTENT, 1)):
            with self.subTest(status=status):
                solver = ExhaustiveSatOracle()
                decision = LogicAgent(encoder=lambda state: cnf, sat_solver=solver).next_move(public_state(1))
                self.assertIs(decision.status, status)
                self.assertIsNone(decision.cell)
                self.assertIsNone(decision.verdict)
                self.assertEqual(len(decision.queries), calls)

    def test_solved_still_checks_consistency(self):
        state = public_state(1, (("A1", Verdict.INNOCENT),))
        for clauses, status in ((((-1,),), MoveStatus.SOLVED),
                                (((1,), (-1,)), MoveStatus.INCONSISTENT)):
            with self.subTest(status=status):
                solver = ExhaustiveSatOracle()
                decision = LogicAgent(encoder=lambda s: CNF(clauses, 1), sat_solver=solver).next_move(state)
                self.assertIs(decision.status, status)
                self.assertEqual(len(solver.calls), 1)
                self.assertIsNone(decision.cell)


class AgentErrorTests(unittest.TestCase):
    def test_timeout_during_consistency_is_not_converted_to_a_verdict(self):
        stats = SolverStats(decisions=2, runtime_seconds=0.01)
        original = SolverTimeoutError(stats)
        solver = Mock(side_effect=original)
        agent = LogicAgent(encoder=lambda s: CNF((), 1), sat_solver=solver)
        with self.assertRaises(SolverTimeoutError) as caught:
            agent.next_move(public_state(1))
        error = caught.exception
        self.assertIs(error.__cause__, original)
        self.assertIs(error.stats, stats)
        self.assertEqual(len(error.queries), 1)
        self.assertEqual(error.queries[0].assumptions, ())
        self.assertIs(error.queries[0].outcome, QueryOutcome.TIMEOUT)
        self.assertIs(error.queries[0].stats, stats)

    def test_timeout_retains_all_completed_calls_and_correct_engine_label(self):
        first_stats = SolverStats(propagations=1)
        second_stats = SolverStats(propagations=2)
        partial = SolverStats(decisions=3, runtime_seconds=0.02)
        original = SolverTimeoutError(partial)
        solver = Mock(side_effect=[SatResult(True, {1: False}, first_stats),
                                   SatResult(True, {1: False}, second_stats), original])
        agent = LogicAgent(encoder=lambda s: CNF((), 1), sat_solver=solver)
        with self.assertRaises(SolverTimeoutError) as caught:
            agent.classify(public_state(1), caller=QueryCaller.ENGINE)
        queries = caught.exception.queries
        self.assertEqual([q.assumptions for q in queries], [(), (-1,), (1,)])
        self.assertEqual([q.outcome for q in queries], [QueryOutcome.SAT, QueryOutcome.SAT, QueryOutcome.TIMEOUT])
        self.assertTrue(all(q.caller is QueryCaller.ENGINE for q in queries))
        self.assertIs(queries[-1].stats, partial)
        self.assertEqual(sum(q.stats.decisions for q in queries), 3)
        self.assertEqual(solver.call_count, 3)

    def test_query_history_does_not_leak_across_timeouts_and_later_calls(self):
        sat = SatResult(True, {1: False}, SolverStats())
        unrelated = SatQuery(QueryCaller.ENGINE, (99,), QueryOutcome.SAT, SolverStats())
        timeout = SolverTimeoutError(SolverStats(), queries=(unrelated,))
        solver = Mock(side_effect=[sat, timeout, sat, sat, sat])
        agent = LogicAgent(encoder=lambda s: CNF((), 1), sat_solver=solver)
        with self.assertRaises(SolverTimeoutError) as caught:
            agent.classify(public_state(1))
        self.assertEqual([q.assumptions for q in caught.exception.queries], [(), (-1,)])
        later = agent.classify(public_state(1))
        self.assertEqual([q.assumptions for q in later.queries], [(), (-1,), (1,)])
        self.assertTrue(all(q.caller is QueryCaller.AGENT for q in later.queries))

    def test_incompatible_solver_answers_raise_instead_of_claiming_a_verdict(self):
        solver = Mock(side_effect=[SatResult(True, {1: False}, SolverStats()),
                                   SatResult(False, None, SolverStats()),
                                   SatResult(False, None, SolverStats())])
        agent = LogicAgent(encoder=lambda s: CNF((), 1), sat_solver=solver)
        with self.assertRaisesRegex(RuntimeError, "consistency"):
            agent.classify(public_state(1))

    def test_encoder_errors_propagate_without_calling_sat(self):
        error = PuzzleValidationError("bad clue")
        solver = Mock()
        agent = LogicAgent(encoder=Mock(side_effect=error), sat_solver=solver)
        with self.assertRaises(PuzzleValidationError) as caught:
            agent.classify(public_state(1))
        self.assertIs(caught.exception, error)
        solver.assert_not_called()

    def test_invalid_public_metadata_rejected_before_encoding(self):
        valid = public_state(2)
        invalid = (
            replace(valid, size=0),
            replace(valid, characters=valid.characters[:-1]),
            replace(valid, characters=valid.characters[:3] + (valid.characters[0],)),
            replace(valid, characters=(Character("Z1", "Invalid", "Cook"),) + valid.characters[1:]),
            replace(valid, known_verdicts=(("A1", Verdict.UNKNOWN),)),
            replace(valid, known_verdicts=(("A1", "CRIMINAL"),)),
            replace(valid, known_verdicts=(("C1", Verdict.CRIMINAL),)),
            replace(valid, known_verdicts=(("A1", Verdict.CRIMINAL), ("A1", Verdict.INNOCENT))),
            replace(valid, known_verdicts=(("A1",),)),
        )
        for state in invalid:
            with self.subTest(state=state):
                encoder, solver = Mock(), Mock()
                with self.assertRaises(PuzzleValidationError):
                    LogicAgent(encoder=encoder, sat_solver=solver).classify(state)
                encoder.assert_not_called()
                solver.assert_not_called()

    def test_wrong_object_or_caller_is_not_treated_as_public_knowledge(self):
        for state, caller in ((object(), QueryCaller.AGENT), (public_state(1), "ENGINE")):
            with self.subTest(state=state, caller=caller):
                encoder, solver = Mock(), Mock()
                with self.assertRaises(TypeError):
                    LogicAgent(encoder=encoder, sat_solver=solver).classify(state, caller=caller)
                encoder.assert_not_called()
                solver.assert_not_called()

    def test_incompatible_cnf_counts_stop_before_sat(self):
        for cnf in (CNF((), 3), CNF((), 4, -1), CNF((), 4, True)):
            with self.subTest(cnf=cnf):
                solver = Mock()
                with self.assertRaises(RuntimeError):
                    LogicAgent(encoder=lambda s: cnf, sat_solver=solver).classify(public_state(2))
                solver.assert_not_called()

    def test_wrong_dependency_result_types_are_not_silently_coerced(self):
        with self.assertRaises(TypeError):
            LogicAgent(encoder=lambda s: "SAT").classify(public_state(1))
        for result in (True, SatResult("SAT", {1: False}, SolverStats())):
            with self.subTest(result=result):
                with self.assertRaises(TypeError):
                    LogicAgent(encoder=lambda s: CNF((), 1), sat_solver=Mock(return_value=result)).classify(public_state(1))

    def test_invalid_dependencies_and_timeout_settings_fail_early(self):
        for timeout in (0, -1, True, "1", float("nan"), float("inf")):
            with self.subTest(timeout=timeout):
                with self.assertRaises(ValueError):
                    LogicAgent(sat_timeout_seconds=timeout)
        for kwargs in ({"encoder": 1}, {"sat_solver": False}):
            with self.subTest(kwargs=kwargs):
                with self.assertRaises(TypeError):
                    LogicAgent(**kwargs)


if __name__ == "__main__":
    unittest.main()
