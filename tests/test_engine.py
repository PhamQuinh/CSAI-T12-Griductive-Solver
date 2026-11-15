"""Unit tests for GameEngine (Task D)."""

import unittest
from pathlib import Path
from unittest.mock import Mock

from griductive.agent.solver import Classification, MoveDecision, MoveStatus
from griductive.agent.trace import QueryCaller, QueryOutcome, RunOutcome, SatQuery
from griductive.application.controller import GameController
from griductive.core.errors import InvalidActionError, SolverTimeoutError
from griductive.core.models import Character, Clue, ClueType, PublicState, Verdict, validate_public_state
from griductive.game.engine import GameEngine
from griductive.game.loader import load_puzzle
from griductive.game.models import Card, Puzzle, SubmissionResult, SubmissionStatus
from griductive.sat.dpll import SolverStats

ROOT = Path(__file__).resolve().parents[1]


def make_dummy_query(caller=QueryCaller.ENGINE, outcome=QueryOutcome.SAT):
    return SatQuery(caller, (), outcome, SolverStats())


class GameEngineTests(unittest.TestCase):
    def setUp(self):
        self.puzzle = load_puzzle(ROOT / "data/puzzles/demo_3x3_chain.json")
        self.classifier = Mock()
        self.engine = GameEngine(self.puzzle, classify_public=self.classifier)

    def test_constructor_type_validation(self):
        with self.assertRaises(TypeError):
            GameEngine("not_a_puzzle", classify_public=self.classifier)
        with self.assertRaises(TypeError):
            GameEngine(self.puzzle, classify_public="not_callable")

    def test_public_state_has_no_hidden_fields(self):
        state = self.engine.public_state()
        self.assertIsInstance(state, PublicState)
        self.assertEqual(state.size, 3)
        self.assertEqual(len(state.characters), 9)
        self.assertEqual(len(state.revealed_clues), 1)
        self.assertEqual(state.revealed_clues[0].id, "clue_A1")
        self.assertEqual(state.known_verdicts, (("A1", Verdict.INNOCENT),))

        # Check that validate_public_state accepts it without errors
        unresolved = validate_public_state(state)
        self.assertEqual(len(unresolved), 8)
        self.assertNotIn("A1", unresolved)

    def test_invalid_action_rejected(self):
        # Invalid cell format / outside board
        with self.assertRaises(InvalidActionError):
            self.engine.submit("D1", Verdict.CRIMINAL)
        with self.assertRaises(InvalidActionError):
            self.engine.submit("invalid", Verdict.CRIMINAL)
        with self.assertRaises(InvalidActionError):
            self.engine.submit(123, Verdict.CRIMINAL)

        # UNKNOWN verdict
        with self.assertRaises(InvalidActionError):
            self.engine.submit("B1", Verdict.UNKNOWN)

        # Already revealed cell
        with self.assertRaises(InvalidActionError):
            self.engine.submit("A1", Verdict.INNOCENT)

    def test_guessing_without_proof_returns_not_provable_and_does_not_mutate(self):
        queries = (make_dummy_query(),)
        self.classifier.return_value = Classification(
            consistent=True,
            verdicts=(("B1", Verdict.UNKNOWN), ("C1", Verdict.UNKNOWN)),
            queries=queries,
        )

        state_before = self.engine.public_state()
        result = self.engine.submit("B1", Verdict.CRIMINAL)

        self.assertIsInstance(result, SubmissionResult)
        self.assertEqual(result.status, SubmissionStatus.NOT_PROVABLE)
        self.assertEqual(result.queries, queries)
        self.assertIsNone(result.revealed_clue)

        state_after = self.engine.public_state()
        self.assertEqual(state_before, state_after)

    def test_contradicted_verdict_returns_contradicted_and_does_not_mutate(self):
        queries = (make_dummy_query(),)
        self.classifier.return_value = Classification(
            consistent=True,
            verdicts=(("B1", Verdict.INNOCENT),),
            queries=queries,
        )

        state_before = self.engine.public_state()
        result = self.engine.submit("B1", Verdict.CRIMINAL)

        self.assertEqual(result.status, SubmissionStatus.CONTRADICTED)
        self.assertEqual(result.queries, queries)
        self.assertIsNone(result.revealed_clue)
        self.assertEqual(state_before, self.engine.public_state())

    def test_inconsistent_kb_returns_inconsistent(self):
        queries = (make_dummy_query(outcome=QueryOutcome.UNSAT),)
        self.classifier.return_value = Classification(
            consistent=False,
            verdicts=(),
            queries=queries,
        )

        result = self.engine.submit("B1", Verdict.CRIMINAL)
        self.assertEqual(result.status, SubmissionStatus.INCONSISTENT)
        self.assertEqual(result.queries, queries)
        self.assertIsNone(result.revealed_clue)

    def test_accepted_verdict_reveals_card_and_clue(self):
        queries = (make_dummy_query(),)
        self.classifier.return_value = Classification(
            consistent=True,
            verdicts=(("B1", Verdict.CRIMINAL),),
            queries=queries,
        )

        result = self.engine.submit("B1", Verdict.CRIMINAL)
        self.assertEqual(result.status, SubmissionStatus.ACCEPTED)
        self.assertEqual(result.queries, queries)
        self.assertIsNotNone(result.revealed_clue)
        self.assertEqual(result.revealed_clue.id, "clue_B1")

        state = self.engine.public_state()
        self.assertEqual(len(state.revealed_clues), 2)
        self.assertEqual(state.revealed_clues[1].id, "clue_B1")
        self.assertEqual(state.known_verdicts, (("A1", Verdict.INNOCENT), ("B1", Verdict.CRIMINAL)))

    def test_proof_contradicting_stored_solution_raises_runtime_error(self):
        queries = (make_dummy_query(),)
        self.classifier.return_value = Classification(
            consistent=True,
            verdicts=(("B1", Verdict.INNOCENT),),
            queries=queries,
        )
        state_before = self.engine.public_state()

        with self.assertRaises(RuntimeError):
            self.engine.submit("B1", Verdict.INNOCENT)

        self.assertEqual(state_before, self.engine.public_state())

    def test_invalid_classifier_queries_do_not_mutate_state_on_accept(self):
        bad_queries = (make_dummy_query(caller=QueryCaller.AGENT),)
        self.classifier.return_value = Classification(
            consistent=True,
            verdicts=(("B1", Verdict.CRIMINAL),),
            queries=bad_queries,
        )
        state_before = self.engine.public_state()

        with self.assertRaises(ValueError):
            self.engine.submit("B1", Verdict.CRIMINAL)

        self.assertEqual(state_before, self.engine.public_state())

    def test_classifier_returning_invalid_type_raises_type_error(self):
        self.classifier.return_value = "not_a_classification"
        with self.assertRaises(TypeError):
            self.engine.submit("B1", Verdict.CRIMINAL)

    def test_timeout_propagates_without_mutating_state(self):
        self.classifier.side_effect = SolverTimeoutError(SolverStats())
        state_before = self.engine.public_state()

        with self.assertRaises(SolverTimeoutError):
            self.engine.submit("B1", Verdict.CRIMINAL)

        self.assertEqual(state_before, self.engine.public_state())

    def test_restart_restores_initial_state(self):
        queries = (make_dummy_query(),)
        self.classifier.return_value = Classification(
            consistent=True,
            verdicts=(("B1", Verdict.CRIMINAL),),
            queries=queries,
        )
        self.engine.submit("B1", Verdict.CRIMINAL)
        self.assertEqual(len(self.engine.public_state().revealed_clues), 2)

        self.engine.restart()
        state = self.engine.public_state()
        self.assertEqual(len(state.revealed_clues), 1)
        self.assertEqual(state.revealed_clues[0].id, "clue_A1")
        self.assertEqual(state.known_verdicts, (("A1", Verdict.INNOCENT),))

    def test_controller_integration_solve_loop(self):
        # Verify controller can orchestrate the real GameEngine through iter_solve
        reveals = [
            ("B1", Verdict.CRIMINAL),
            ("C1", Verdict.CRIMINAL),
            ("A2", Verdict.INNOCENT),
            ("B2", Verdict.INNOCENT),
            ("C2", Verdict.CRIMINAL),
            ("A3", Verdict.CRIMINAL),
            ("B3", Verdict.INNOCENT),
            ("C3", Verdict.INNOCENT),
        ]

        def scripted_classify(state, caller=QueryCaller.ENGINE):
            q = (make_dummy_query(caller=caller),)
            idx = len(state.known_verdicts) - 1
            if idx < len(reveals):
                cell, v = reveals[idx]
                return Classification(True, ((cell, v),), q)
            return Classification(True, (), q)

        self.classifier.side_effect = scripted_classify

        class StepAgent:
            def next_move(self, state):
                q = (make_dummy_query(caller=QueryCaller.AGENT),)
                idx = len(state.known_verdicts) - 1
                if idx < len(reveals):
                    cell, v = reveals[idx]
                    return MoveDecision(MoveStatus.FORCED, cell, v, q)
                return MoveDecision(MoveStatus.SOLVED, queries=q)

        agent = StepAgent()
        controller = GameController(self.engine, agent, puzzle_id=self.puzzle.id)
        decisions = list(controller.iter_solve())

        self.assertEqual(len(decisions), 9)
        self.assertEqual(controller.trace.outcome, RunOutcome.SOLVED)
        self.assertEqual(len(self.engine.public_state().known_verdicts), 9)


if __name__ == "__main__":
    unittest.main()
