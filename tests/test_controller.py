"""Exercise the real controller against public-only scripted ports."""

import json
import tempfile
import unittest
from copy import deepcopy
from dataclasses import replace
from pathlib import Path
from threading import Event, Thread
from unittest.mock import Mock

from griductive.agent.solver import LogicAgent, MoveDecision, MoveStatus
from griductive.agent.trace import QueryCaller, QueryOutcome, RunOutcome
from griductive.application.controller import GameController
from griductive.core.errors import InvalidActionError, PuzzleValidationError, SolverTimeoutError
from griductive.core.models import Character, Clue, ClueType, PublicState, Verdict
from griductive.game.models import SubmissionResult, SubmissionStatus
from griductive.logic.cnf import CNF
from griductive.sat.dpll import SolverStats

from support_agent import ExhaustiveSatOracle, public_state
from support_controller import ScriptedGame, fixture_clue, query


def two_step_case():
    # Three givens leave one unknown on a 2x2 board. A clue ID is deliberately
    # unrelated to the cell name: controller must use public content, not names.
    initial = replace(public_state(2, (("A1", Verdict.INNOCENT),
                                      ("A2", Verdict.INNOCENT), ("B2", Verdict.CRIMINAL))),
                      revealed_clues=(Clue("initial_fact", ClueType.FACT,
                                           people=("B1",), status=Verdict.CRIMINAL),))
    new_clue = Clue("arbitrary_new_id", ClueType.SAME, people=("B1", "B2"))
    after = replace(initial, known_verdicts=initial.known_verdicts + (("B1", Verdict.CRIMINAL),),
                    revealed_clues=initial.revealed_clues + (new_clue,))
    decision = MoveDecision(MoveStatus.FORCED, "B1", Verdict.CRIMINAL, (query(),))
    accepted = SubmissionResult(SubmissionStatus.ACCEPTED,
                                (query(QueryCaller.ENGINE),), new_clue)
    terminal = MoveDecision(MoveStatus.SOLVED, queries=(query(),))
    game = ScriptedGame(initial, (("B1", Verdict.CRIMINAL, after, accepted),))
    agent = Mock()
    agent.next_move.side_effect = [decision, terminal]
    return game, agent, decision, accepted, after


class ControllerFlowTests(unittest.TestCase):
    def test_initial_session_contains_only_public_state_and_stable_mapping(self):
        game, agent, _, _, _ = two_step_case()
        controller = GameController(game, agent, puzzle_id="test_puzzle")
        self.assertEqual(controller.trace.puzzle_id, "test_puzzle")
        self.assertEqual(controller.trace.variable_map, {"A1": 1, "B1": 2, "A2": 3, "B2": 4})
        self.assertIs(controller.trace.initial_state, game.state)
        self.assertIsNone(controller.trace.outcome)
        self.assertEqual(controller.trace.steps, [])
        agent.next_move.assert_not_called()
        self.assertEqual(game.submit_calls, [])

    def test_hint_does_not_submit_or_modify_session_trace(self):
        game, agent, decision, _, _ = two_step_case()
        controller = GameController(game, agent, puzzle_id="hint")
        before = deepcopy(controller.trace.to_dict())
        state = game.state
        self.assertEqual(controller.hint(), decision)
        self.assertEqual(controller.trace.to_dict(), before)
        self.assertIs(game.state, state)
        self.assertEqual(game.submit_calls, [])

    def test_hint_timeout_does_not_pollute_auto_solve_measurements(self):
        game, agent, _, _, _ = two_step_case()
        error = SolverTimeoutError(SolverStats(), queries=(query(outcome=QueryOutcome.TIMEOUT),))
        agent.next_move.side_effect = error
        controller = GameController(game, agent, puzzle_id="hint_timeout")
        before = deepcopy(controller.trace.to_dict())
        with self.assertRaises(SolverTimeoutError):
            controller.hint()
        self.assertEqual(controller.trace.to_dict(), before)
        self.assertEqual(game.submit_calls, [])

    def test_step_records_one_reveal_and_all_agent_engine_queries(self):
        game, agent, decision, accepted, after = two_step_case()
        controller = GameController(game, agent, puzzle_id="one_step")
        self.assertIs(controller.step(), decision)
        self.assertEqual(game.submit_calls, [("B1", Verdict.CRIMINAL)])
        self.assertEqual(len(controller.trace.steps), 1)
        record = controller.trace.steps[0]
        self.assertEqual(record.step, 1)
        self.assertEqual(record.active_clue_ids, ("initial_fact",))
        self.assertEqual(record.queries, decision.queries + accepted.queries)
        self.assertEqual(record.revealed_clue_id, "arbitrary_new_id")
        self.assertEqual(record.revealed_clue, accepted.revealed_clue)
        self.assertEqual(game.state, after)
        self.assertEqual(controller.trace.final_queries, ())
        self.assertIsNone(controller.trace.outcome)

    def test_iterator_reaches_terminal_and_cached_terminal_does_not_replay_sat(self):
        game, agent, _, _, _ = two_step_case()
        controller = GameController(game, agent, puzzle_id="auto")
        decisions = list(controller.iter_solve())
        self.assertEqual([d.status for d in decisions], [MoveStatus.FORCED, MoveStatus.SOLVED])
        self.assertIs(controller.trace.outcome, RunOutcome.SOLVED)
        self.assertEqual(len(controller.trace.final_queries), 1)
        saved = deepcopy(controller.trace.to_dict())
        self.assertIs(controller.step(), decisions[-1])
        self.assertEqual(agent.next_move.call_count, 2)
        self.assertEqual(controller.trace.to_dict(), saved)

    def test_real_agent_can_drive_controller_without_real_encoder_or_engine(self):
        game, _, _, _, _ = two_step_case()
        oracle = ExhaustiveSatOracle()
        cnf = CNF(((-1,), (2,), (-3,), (4,)), 4)
        agent = LogicAgent(encoder=lambda state: cnf, sat_solver=oracle)
        controller = GameController(game, agent, puzzle_id="actual_agent")
        self.assertEqual([d.status for d in controller.iter_solve()],
                         [MoveStatus.FORCED, MoveStatus.SOLVED])
        self.assertEqual(len(oracle.calls), 4)  # 3 calls before reveal, 1 at terminal.
        self.assertEqual(len(controller.trace.steps[0].queries), 4)  # + scripted Engine query.
        self.assertEqual(len(controller.trace.final_queries), 1)

    def test_full_shared_sample_reveal_sequence_with_scripted_ports(self):
        root = Path(__file__).resolve().parents[1]
        puzzle = json.loads((root / "data/puzzles/demo_3x3_chain.json").read_text(encoding="utf-8"))
        expected = json.loads((root / "tests/fixtures/demo_3x3_chain_expected.json").read_text(encoding="utf-8"))
        cards = puzzle["cards"]
        characters = tuple(Character(**card["character"]) for card in cards)
        # Only the already-revealed fixture clue is materialized at the start.
        clue_a = fixture_clue(cards[0]["hidden_clue"])
        state = PublicState(3, characters, (clue_a,), (("A1", Verdict.INNOCENT),))
        initial = state
        script, decisions = [], []
        for card, move in zip(cards[1:], expected["expected_reveals"]):
            clue = fixture_clue(card["hidden_clue"])
            state = replace(state, known_verdicts=state.known_verdicts + ((move["cell"], Verdict(move["verdict"])),),
                            revealed_clues=state.revealed_clues + (clue,))
            script.append((move["cell"], Verdict(move["verdict"]), state,
                           SubmissionResult(SubmissionStatus.ACCEPTED, (query(QueryCaller.ENGINE),), clue)))
            decisions.append(MoveDecision(MoveStatus.FORCED, move["cell"], Verdict(move["verdict"]), (query(),)))
        decisions.append(MoveDecision(MoveStatus.SOLVED, queries=(query(),)))
        game = ScriptedGame(initial, script)
        agent = Mock()
        agent.next_move.side_effect = decisions
        controller = GameController(game, agent, puzzle_id=puzzle["id"])
        self.assertEqual(len(list(controller.iter_solve())), 9)
        self.assertEqual([s.cell for s in controller.trace.steps],
                         [m["cell"] for m in expected["expected_reveals"]])
        self.assertEqual([s.step for s in controller.trace.steps], list(range(1, 9)))
        self.assertEqual(len(controller.trace.initial_state.revealed_clues), 1)
        self.assertEqual(len(controller.trace.steps[-1].active_clue_ids), 8)
        self.assertIs(controller.trace.outcome, RunOutcome.SOLVED)

    def test_stuck_and_inconsistent_keep_final_queries_without_submit(self):
        for status, outcome in ((MoveStatus.STUCK, RunOutcome.STUCK),
                                (MoveStatus.INCONSISTENT, RunOutcome.INCONSISTENT)):
            with self.subTest(status=status):
                game = ScriptedGame(public_state(1))
                agent = Mock()
                decision = MoveDecision(status, queries=(query(outcome=(
                    QueryOutcome.UNSAT if status is MoveStatus.INCONSISTENT else QueryOutcome.SAT
                )),))
                agent.next_move.return_value = decision
                controller = GameController(game, agent, puzzle_id="terminal")
                self.assertIs(controller.step(), decision)
                self.assertIs(controller.trace.outcome, outcome)
                self.assertEqual(controller.trace.final_queries, decision.queries)
                self.assertEqual(controller.trace.steps, [])
                self.assertEqual(game.submit_calls, [])

    def test_exported_trace_contains_public_history_and_no_private_labels(self):
        game, agent, _, _, _ = two_step_case()
        controller = GameController(game, agent, puzzle_id="export")
        list(controller.iter_solve())
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "trace.json"
            controller.export_trace(path)
            text = path.read_text(encoding="utf-8")
            data = json.loads(text)
        self.assertEqual(data["outcome"], "SOLVED")
        self.assertEqual(data["steps"][0]["revealed_clue_id"], "arbitrary_new_id")
        self.assertEqual(data["initial_state"]["known_verdicts"],
                         {"A1": "INNOCENT", "A2": "INNOCENT", "B2": "CRIMINAL"})
        self.assertNotIn("hidden_status", text)
        self.assertNotIn("hidden_clue", text)


class ControllerFailureTests(unittest.TestCase):
    def test_rejected_proved_move_is_error_and_not_a_reveal(self):
        for status in (SubmissionStatus.NOT_PROVABLE, SubmissionStatus.CONTRADICTED,
                       SubmissionStatus.INCONSISTENT):
            with self.subTest(status=status):
                game, agent, decision, _, _ = two_step_case()
                result = SubmissionResult(status, (query(QueryCaller.ENGINE),))
                game.submissions = (("B1", Verdict.CRIMINAL, game.state, result),)
                controller = GameController(game, agent, puzzle_id="reject")
                with self.assertRaisesRegex(RuntimeError, "rejected"):
                    controller.step()
                self.assertEqual(controller.trace.steps, [])
                self.assertEqual(len(controller.trace.final_queries), 2)
                self.assertIs(controller.trace.outcome, RunOutcome.ERROR)
                self.assertEqual(game.state, game.initial_state)

    def test_agent_timeout_records_context_and_never_submits(self):
        game, agent, _, _, _ = two_step_case()
        trail = (query(), query(assumptions=(-2,), outcome=QueryOutcome.TIMEOUT))
        error = SolverTimeoutError(trail[-1].stats, queries=trail)
        agent.next_move.side_effect = error
        controller = GameController(game, agent, puzzle_id="agent_timeout")
        with self.assertRaises(SolverTimeoutError) as caught:
            controller.step()
        self.assertIs(caught.exception, error)
        self.assertEqual(controller.trace.final_queries, trail)
        self.assertIs(controller.trace.outcome, RunOutcome.TIMEOUT)
        self.assertEqual(game.submit_calls, [])
        with self.assertRaises(InvalidActionError):
            controller.step()

    def test_engine_timeout_combines_queries_once_and_preserves_state(self):
        game, agent, decision, _, _ = two_step_case()
        partial = SolverStats(decisions=3, runtime_seconds=0.01)
        trail = (query(QueryCaller.ENGINE),
                 replace(query(QueryCaller.ENGINE, (-2,), QueryOutcome.TIMEOUT), stats=partial))
        error = SolverTimeoutError(partial, queries=trail)
        game.submissions = (("B1", Verdict.CRIMINAL, None, error),)
        controller = GameController(game, agent, puzzle_id="engine_timeout")
        with self.assertRaises(SolverTimeoutError):
            controller.step()
        self.assertEqual(controller.trace.final_queries, decision.queries + trail)
        self.assertEqual(sum(q.stats.decisions for q in controller.trace.final_queries), 3)
        self.assertIs(controller.trace.outcome, RunOutcome.TIMEOUT)
        self.assertEqual(controller.trace.steps, [])
        self.assertEqual(game.state, game.initial_state)

    def test_timeout_without_query_context_is_exposed_as_contract_error(self):
        game, agent, _, _, _ = two_step_case()
        agent.next_move.side_effect = SolverTimeoutError(SolverStats())
        controller = GameController(game, agent, puzzle_id="bad_timeout")
        with self.assertRaisesRegex(RuntimeError, "query context"):
            controller.step()
        self.assertIs(controller.trace.outcome, RunOutcome.ERROR)
        self.assertEqual(controller.trace.steps, [])

    def test_invalid_timeout_context_is_not_accepted_as_a_complete_timeout_record(self):
        partial = SolverStats(decisions=3)
        timed_out = replace(query(outcome=QueryOutcome.TIMEOUT), stats=partial)
        invalid_trails = (
            (replace(timed_out, caller=QueryCaller.ENGINE),),
            (timed_out, timed_out),
            (replace(timed_out, stats=SolverStats(decisions=99)),),
        )
        for trail in invalid_trails:
            with self.subTest(trail=trail):
                game, agent, _, _, _ = two_step_case()
                agent.next_move.side_effect = SolverTimeoutError(partial, queries=trail)
                controller = GameController(game, agent, puzzle_id="invalid_context")
                with self.assertRaisesRegex(RuntimeError, "query context"):
                    controller.step()
                self.assertIs(controller.trace.outcome, RunOutcome.ERROR)
                self.assertEqual(controller.trace.final_queries, ())
                self.assertEqual(controller.trace.steps, [])
                self.assertEqual(game.submit_calls, [])

    def test_unreadable_snapshot_before_step_marks_run_as_error_without_guessing(self):
        game, agent, _, _, _ = two_step_case()
        controller = GameController(game, agent, puzzle_id="bad_snapshot")
        game.state = replace(game.state, characters=())
        with self.assertRaises(PuzzleValidationError):
            controller.step()
        self.assertIs(controller.trace.outcome, RunOutcome.ERROR)
        self.assertEqual(controller.trace.steps, [])
        self.assertEqual(controller.trace.final_queries, ())
        self.assertEqual(game.submit_calls, [])
        agent.next_move.assert_not_called()

    def test_incorrect_accepted_transitions_are_not_logged_as_success(self):
        game, _, _, accepted, after = two_step_case()
        initial = game.initial_state
        invalid_after = (
            initial,
            replace(after, known_verdicts=after.known_verdicts[:-1] + (("B1", Verdict.INNOCENT),)),
            replace(after, revealed_clues=initial.revealed_clues),
            replace(after, revealed_clues=(replace(initial.revealed_clues[0], status=Verdict.INNOCENT), accepted.revealed_clue)),
            replace(after, characters=after.characters[::-1]),
            replace(after, revealed_clues=after.revealed_clues + (accepted.revealed_clue,)),
        )
        for snapshot in invalid_after:
            with self.subTest(snapshot=snapshot):
                game, agent, _, accepted, _ = two_step_case()
                game.submissions = (("B1", Verdict.CRIMINAL, snapshot, accepted),)
                controller = GameController(game, agent, puzzle_id="bad_reveal")
                with self.assertRaises((RuntimeError, PuzzleValidationError)):
                    controller.step()
                self.assertIs(controller.trace.outcome, RunOutcome.ERROR)
                self.assertEqual(controller.trace.steps, [])
                self.assertEqual(len(controller.trace.final_queries), 2)

    def test_rejected_move_that_mutates_state_is_contract_error(self):
        game, agent, _, _, after = two_step_case()
        game.submissions = (("B1", Verdict.CRIMINAL, after,
                             SubmissionResult(SubmissionStatus.NOT_PROVABLE)),)
        controller = GameController(game, agent, puzzle_id="mutated_reject")
        with self.assertRaisesRegex(RuntimeError, "mutated"):
            controller.step()
        self.assertIs(controller.trace.outcome, RunOutcome.ERROR)
        self.assertEqual(controller.trace.steps, [])

    def test_invalid_agent_decisions_stop_before_engine_submit(self):
        decisions = (MoveDecision(MoveStatus.FORCED, "A1", Verdict.CRIMINAL, (query(),)),
                     MoveDecision(MoveStatus.FORCED, "B1", Verdict.UNKNOWN, (query(),)),
                     MoveDecision(MoveStatus.SOLVED, queries=(query(),)),
                     MoveDecision(MoveStatus.STUCK, "B1", Verdict.CRIMINAL, (query(),)))
        for decision in decisions:
            with self.subTest(decision=decision):
                game, agent, _, _, _ = two_step_case()
                agent.next_move.side_effect = None
                agent.next_move.return_value = decision
                controller = GameController(game, agent, puzzle_id="bad_decision")
                with self.assertRaises(RuntimeError):
                    controller.step()
                self.assertEqual(game.submit_calls, [])
                self.assertEqual(controller.trace.final_queries, decision.queries)
                self.assertIs(controller.trace.outcome, RunOutcome.ERROR)

    def test_engine_must_return_new_result_contract_not_old_enum(self):
        game, agent, _, _, _ = two_step_case()
        game.submissions = (("B1", Verdict.CRIMINAL, game.state, SubmissionStatus.ACCEPTED),)
        controller = GameController(game, agent, puzzle_id="old_contract")
        with self.assertRaises(TypeError):
            controller.step()
        self.assertIs(controller.trace.outcome, RunOutcome.ERROR)
        self.assertEqual(controller.trace.steps, [])

    def test_unexpected_exception_propagates_and_preserves_available_queries(self):
        game, agent, decision, _, _ = two_step_case()
        error = RuntimeError("Engine failed")
        error.queries = (query(QueryCaller.ENGINE),)
        game.submissions = (("B1", Verdict.CRIMINAL, None, error),)
        controller = GameController(game, agent, puzzle_id="error")
        with self.assertRaises(RuntimeError) as caught:
            controller.step()
        self.assertIs(caught.exception, error)
        self.assertEqual(controller.trace.final_queries, decision.queries + error.queries)
        self.assertIs(controller.trace.outcome, RunOutcome.ERROR)


class ControllerSessionTests(unittest.TestCase):
    def test_external_game_change_requires_explicit_new_session(self):
        game, agent, _, _, after = two_step_case()
        controller = GameController(game, agent, puzzle_id="external")
        old_trace = controller.trace
        game.state = after
        with self.assertRaises(InvalidActionError):
            controller.step()
        agent.next_move.assert_not_called()
        agent.next_move.side_effect = None
        agent.next_move.return_value = MoveDecision(MoveStatus.SOLVED, queries=(query(),))
        controller.start_session()
        self.assertIsNot(controller.trace, old_trace)
        self.assertIs(controller.trace.initial_state, after)
        self.assertEqual(game.restart_calls, 0)
        self.assertIs(controller.step().status, MoveStatus.SOLVED)

    def test_restart_replaces_trace_and_invalidates_old_auto_iterator(self):
        game, agent, decision, _, _ = two_step_case()
        controller = GameController(game, agent, puzzle_id="restart")
        iterator = controller.iter_solve()
        next(iterator)
        old_trace = controller.trace
        controller.restart()
        self.assertEqual(game.restart_calls, 1)
        self.assertEqual(game.state, game.initial_state)
        self.assertIsNot(controller.trace, old_trace)
        self.assertEqual(len(old_trace.steps), 1)
        self.assertEqual(controller.trace.steps, [])
        self.assertIsNone(controller.trace.outcome)
        with self.assertRaises(InvalidActionError):
            next(iterator)
        self.assertEqual(agent.next_move.call_count, 1)
        agent.next_move.side_effect = [decision, MoveDecision(MoveStatus.SOLVED, queries=(query(),))]
        self.assertEqual([d.status for d in controller.iter_solve()],
                         [MoveStatus.FORCED, MoveStatus.SOLVED])
        self.assertEqual(len(controller.trace.steps), 1)
        self.assertEqual(len(old_trace.steps), 1)
        self.assertIs(controller.trace.outcome, RunOutcome.SOLVED)

    def test_iterator_is_bound_to_session_even_before_first_next(self):
        game, agent, _, _, _ = two_step_case()
        controller = GameController(game, agent, puzzle_id="capture")
        iterator = controller.iter_solve()
        controller.start_session()
        with self.assertRaises(InvalidActionError):
            next(iterator)
        agent.next_move.assert_not_called()

    def test_paused_iterator_continues_same_session_without_repeating_move(self):
        game, agent, _, _, _ = two_step_case()
        controller = GameController(game, agent, puzzle_id="pause")
        iterator = controller.iter_solve()
        self.assertIs(next(iterator).status, MoveStatus.FORCED)
        self.assertIsNone(controller.trace.outcome)
        self.assertIs(next(iterator).status, MoveStatus.SOLVED)
        with self.assertRaises(StopIteration):
            next(iterator)
        self.assertEqual(len(game.submit_calls), 1)

    def test_failed_restart_does_not_erase_previous_trace(self):
        game, agent, _, _, _ = two_step_case()
        controller = GameController(game, agent, puzzle_id="restart_error")
        controller.step()
        saved = controller.trace
        game.restart_error = RuntimeError("Restart failed")
        with self.assertRaises(RuntimeError):
            controller.restart()
        self.assertIs(controller.trace, saved)
        self.assertEqual(len(controller.trace.steps), 1)

    def test_session_can_retry_after_timeout_without_mixing_history(self):
        game, agent, decision, _, _ = two_step_case()
        trail = (query(outcome=QueryOutcome.TIMEOUT),)
        agent.next_move.side_effect = [SolverTimeoutError(SolverStats(), queries=trail), decision]
        controller = GameController(game, agent, puzzle_id="retry")
        with self.assertRaises(SolverTimeoutError):
            controller.step()
        previous = controller.trace
        controller.start_session()
        controller.step()
        self.assertIs(previous.outcome, RunOutcome.TIMEOUT)
        self.assertEqual(controller.trace.final_queries, ())
        self.assertEqual(len(controller.trace.steps), 1)

    def test_concurrent_restart_and_hint_are_rejected_while_step_is_running(self):
        game, agent, decision, _, _ = two_step_case()
        entered, release = Event(), Event()
        results = []

        def slow_move(state):
            entered.set()
            if not release.wait(3):
                raise RuntimeError("Test timed out waiting for release")
            return decision

        agent.next_move.side_effect = slow_move
        controller = GameController(game, agent, puzzle_id="busy")

        def run():
            try:
                results.append(controller.step())
            except Exception as error:
                results.append(error)

        worker = Thread(target=run, daemon=True)
        worker.start()
        try:
            self.assertTrue(entered.wait(3))
            for operation in (controller.hint, controller.restart, controller.start_session):
                with self.assertRaises(InvalidActionError):
                    operation()
        finally:
            release.set()
            worker.join(3)
        self.assertFalse(worker.is_alive())
        self.assertEqual(results, [decision])
        self.assertEqual(game.restart_calls, 0)


if __name__ == "__main__":
    unittest.main()
