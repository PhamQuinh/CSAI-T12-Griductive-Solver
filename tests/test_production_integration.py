"""Task A acceptance with production Encoder, DPLL, Engine and controller."""

from dataclasses import replace
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from griductive.agent.solver import LogicAgent, MoveStatus
from griductive.agent.trace import QueryCaller, QueryOutcome, RunOutcome
from griductive.application.controller import GameController
from griductive.core.errors import InvalidActionError, SolverTimeoutError
from griductive.core.models import Clue, ClueType, Verdict
from griductive.game.engine import GameEngine
from griductive.game.loader import load_puzzle
from griductive.game.models import SubmissionStatus
from griductive.logic.encoder import encode_clues, encode_public_state
from griductive.logic.uniqueness import Uniqueness, check_uniqueness_detailed
from griductive.sat.dpll import solve
from support_clock import FakeClock

ROOT = Path(__file__).resolve().parents[1]
PUZZLES = tuple(sorted((ROOT / "data/puzzles").glob("*.json")))
CHAIN = ("B1", "C1", "A2", "B2", "C2", "A3", "B3", "C3")


def session(agent=None, puzzle=None):
    puzzle = puzzle or load_puzzle(ROOT / "data/puzzles/demo_3x3_chain.json")
    agent = agent or LogicAgent()
    engine = GameEngine(puzzle, classify_public=agent.classify)
    return puzzle, agent, engine, GameController(engine, agent, puzzle_id=puzzle.id)


class ProductionIntegrationTests(unittest.TestCase):
    def test_initial_snapshot_and_entailment(self):
        _, agent, engine, _ = session()
        state = engine.public_state()
        self.assertEqual(state.known_verdicts, (("A1", Verdict.INNOCENT),))
        self.assertEqual(tuple(c.id for c in state.revealed_clues), ("clue_A1",))
        cnf = encode_public_state(state)
        self.assertTrue(solve(cnf).satisfiable)
        self.assertFalse(solve(cnf, (-2,)).satisfiable)
        result = agent.classify(state)
        self.assertTrue(result.consistent)
        self.assertEqual(dict(result.verdicts), {
            c: Verdict.CRIMINAL if c == "B1" else Verdict.UNKNOWN for c in CHAIN
        })
        self.assertEqual(len(result.queries), 17)

    def test_rejected_and_accepted_submissions(self):
        _, _, engine, _ = session()
        initial = engine.public_state()
        for cell, verdict, expected in (
            ("C1", Verdict.CRIMINAL, SubmissionStatus.NOT_PROVABLE),
            ("B1", Verdict.INNOCENT, SubmissionStatus.CONTRADICTED),
        ):
            with self.subTest(cell=cell):
                result = engine.submit(cell, verdict)
                self.assertIs(result.status, expected)
                self.assertIsNone(result.revealed_clue)
                self.assertEqual(engine.public_state(), initial)
                self.assertEqual(len(result.queries), 17)
                self.assertTrue(all(q.caller is QueryCaller.ENGINE for q in result.queries))
        result = engine.submit("B1", Verdict.CRIMINAL)
        self.assertIs(result.status, SubmissionStatus.ACCEPTED)
        self.assertEqual(result.revealed_clue.id, "clue_B1")
        self.assertTrue(all(q.caller is QueryCaller.ENGINE for q in result.queries))
        self.assertEqual(len(engine.public_state().revealed_clues), 2)

    def test_demo_trace_and_public_only_export(self):
        _, _, _, controller = session()
        decisions = list(controller.iter_solve())
        trace = controller.trace
        self.assertEqual(tuple(s.cell for s in trace.steps), CHAIN)
        self.assertEqual(len(decisions), 9)
        self.assertIs(decisions[-1].status, MoveStatus.SOLVED)
        for index, step in enumerate(trace.steps):
            # Agent and fresh Engine verification both classify all unresolved cells.
            per_caller = 1 + 2 * (8 - index)
            self.assertEqual(len(step.queries), 2 * per_caller)
            self.assertTrue(all(q.caller is QueryCaller.AGENT for q in step.queries[:per_caller]))
            self.assertTrue(all(q.caller is QueryCaller.ENGINE for q in step.queries[per_caller:]))
            self.assertTrue(all(q.outcome in (QueryOutcome.SAT, QueryOutcome.UNSAT)
                                for q in step.queries))
            self.assertEqual(len(step.active_clue_ids), index + 1)
        self.assertEqual(len(trace.final_queries), 1)
        self.assertIs(trace.final_queries[0].caller, QueryCaller.AGENT)
        before = trace.to_dict()
        with TemporaryDirectory() as tmp:
            out = Path(tmp) / "trace.json"
            controller.export_trace(out)
            data = json.loads(out.read_text(encoding="utf-8"))
        self.assertEqual(data["schema_version"], 1)
        self.assertEqual(data["outcome"], "SOLVED")
        self.assertEqual(len(data["steps"]), 8)
        self.assertEqual(len(data["initial_state"]["revealed_clues"]), 1)
        self.assertNotIn("hidden_status", json.dumps(data))
        self.assertNotIn("hidden_clue", json.dumps(data))
        self.assertNotIn("assignment", json.dumps(data))
        self.assertEqual(trace.to_dict(), before)
        self.assertIs(controller.step(), decisions[-1])
        self.assertEqual(trace.to_dict(), before)

    def test_six_puzzles_and_separate_full_clue_uniqueness(self):
        self.assertGreaterEqual(len(PUZZLES), 6)
        for path in PUZZLES:
            with self.subTest(puzzle=path.name):
                puzzle, _, engine, controller = session(puzzle=load_puzzle(path))
                list(controller.iter_solve())
                self.assertIs(controller.trace.outcome, RunOutcome.SOLVED)
                self.assertEqual(len(controller.trace.steps), puzzle.size ** 2 - 1)
                # Hidden data is used only here for post-run verification/offline check.
                self.assertEqual(dict(engine.public_state().known_verdicts), {
                    c.character.cell: c.hidden_status for c in puzzle.cards
                })
                trace_before = controller.trace.to_dict()
                public_before = engine.public_state()
                full = encode_clues(tuple(c.hidden_clue for c in puzzle.cards), puzzle.size)
                report = check_uniqueness_detailed(full)
                self.assertIs(report.status, Uniqueness.UNIQUE)
                self.assertTrue(report.first.satisfiable)
                self.assertFalse(report.second.satisfiable)
                self.assertEqual(controller.trace.to_dict(), trace_before)
                self.assertEqual(engine.public_state(), public_before)

    def test_hint_restart_and_iterator_invalidation(self):
        _, _, engine, controller = session()
        initial = engine.public_state()
        before = controller.trace.to_dict()
        self.assertEqual(controller.hint().cell, "B1")
        self.assertEqual(engine.public_state(), initial)
        self.assertEqual(controller.trace.to_dict(), before)
        iterator = controller.iter_solve()
        next(iterator)
        old_trace = controller.trace
        controller.restart()
        self.assertEqual(engine.public_state(), initial)
        self.assertEqual(len(old_trace.steps), 1)
        self.assertFalse(controller.trace.steps)
        self.assertIsNone(controller.trace.outcome)
        with self.assertRaises(InvalidActionError):
            next(iterator)
        list(controller.iter_solve())
        self.assertIs(controller.trace.outcome, RunOutcome.SOLVED)

    def test_real_stuck_state_does_not_guess(self):
        puzzle, _, _, _ = session()
        first = replace(puzzle.cards[0], hidden_clue=Clue(
            "only_known_fact", ClueType.FACT, people=("A1",), status=Verdict.INNOCENT))
        puzzle = replace(puzzle, cards=(first,) + puzzle.cards[1:])
        _, _, engine, controller = session(puzzle=puzzle)
        initial = engine.public_state()
        decisions = list(controller.iter_solve())
        self.assertEqual([d.status for d in decisions], [MoveStatus.STUCK])
        self.assertIs(controller.trace.outcome, RunOutcome.STUCK)
        self.assertFalse(controller.trace.steps)
        self.assertEqual(engine.public_state(), initial)
        self.assertEqual(len(controller.trace.final_queries), 17)

    def test_inconsistent_public_state_stops_at_consistency_query(self):
        _, agent, engine, _ = session()
        # Deliberately invalid KB at logic boundary, not a puzzle accepted by loader.
        state = replace(engine.public_state(), revealed_clues=(Clue(
            "contradiction", ClueType.FACT, people=("A1",), status=Verdict.CRIMINAL),))
        decision = agent.next_move(state)
        self.assertIs(decision.status, MoveStatus.INCONSISTENT)
        self.assertIsNone(decision.cell)
        self.assertEqual(len(decision.queries), 1)
        self.assertIs(decision.queries[0].outcome, QueryOutcome.UNSAT)

    def test_real_agent_timeout_keeps_query_and_does_not_reveal(self):
        _, _, engine, controller = session(agent=LogicAgent(sat_timeout_seconds=0.5))
        initial = engine.public_state()
        with patch("griductive.sat.dpll.perf_counter", FakeClock(step=1)):
            with self.assertRaises(SolverTimeoutError) as caught:
                controller.step()
        self.assertEqual(engine.public_state(), initial)
        self.assertFalse(controller.trace.steps)
        self.assertIs(controller.trace.outcome, RunOutcome.TIMEOUT)
        self.assertEqual(len(controller.trace.final_queries), 1)
        query = controller.trace.final_queries[-1]
        self.assertIs(query.caller, QueryCaller.AGENT)
        self.assertIs(query.outcome, QueryOutcome.TIMEOUT)
        self.assertEqual(query.stats, caught.exception.stats)

    def test_real_engine_timeout_retains_both_phases(self):
        puzzle = load_puzzle(ROOT / "data/puzzles/demo_3x3_chain.json")
        agent = LogicAgent(sat_timeout_seconds=0.5)
        clock = FakeClock()

        def verify(state, *, caller):
            clock.step = 1
            return agent.classify(state, caller=caller)

        engine = GameEngine(puzzle, classify_public=verify)
        controller = GameController(engine, agent, puzzle_id=puzzle.id)
        initial = engine.public_state()
        with patch("griductive.sat.dpll.perf_counter", clock):
            with self.assertRaises(SolverTimeoutError) as caught:
                controller.step()
        self.assertEqual(engine.public_state(), initial)
        self.assertIs(controller.trace.outcome, RunOutcome.TIMEOUT)
        self.assertFalse(controller.trace.steps)
        trail = controller.trace.final_queries
        self.assertEqual(len(trail), 18)
        self.assertTrue(all(q.caller is QueryCaller.AGENT for q in trail[:-1]))
        self.assertIs(trail[-1].caller, QueryCaller.ENGINE)
        self.assertIs(trail[-1].outcome, QueryOutcome.TIMEOUT)
        self.assertEqual(trail[-1].stats, caught.exception.stats)


if __name__ == "__main__":
    unittest.main()
