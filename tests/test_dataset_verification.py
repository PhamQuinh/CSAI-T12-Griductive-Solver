"""Three-layer dataset verification test suite (Task D).

Layer 1: Schema and Clue Truth under stored hidden solution (via load_puzzle).
Layer 2: Uniqueness of full clue set (exactly one model across all 2^(N^2) assignments).
Layer 3: Sequential solvability from initially_revealed (every step has a forced deduction).
"""

from collections import Counter
import itertools
import unittest
from pathlib import Path

from griductive.agent.solver import Classification, LogicAgent
from griductive.agent.trace import QueryCaller, QueryOutcome, RunOutcome, SatQuery
from griductive.application.controller import GameController
from griductive.core.models import ClueType, PublicState, Verdict
from griductive.core.variables import cell_to_variable
from griductive.game.engine import GameEngine
from griductive.game.loader import load_puzzle
from griductive.game.models import SubmissionStatus
from griductive.logic.encoder import encode_clues
from griductive.logic.semantics import evaluate_clue
from griductive.logic.uniqueness import Uniqueness, check_uniqueness_detailed
from griductive.sat.dpll import SolverStats

ROOT = Path(__file__).resolve().parents[1]
PUZZLES_DIR = ROOT / "data/puzzles"

PUZZLE_FILES = (
    "demo_3x3_chain.json",
    "puzzle_3x3_counting.json",
    "puzzle_3x3_extensions.json",
    "puzzle_4x4_basic.json",
    "puzzle_4x4_mixed.json",
    "puzzle_4x4_extensions.json",
)
LARGE_PUZZLE_FILES = tuple(
    path.name for path in sorted(PUZZLES_DIR.glob("puzzle_5x5_*.json"))
)


def _all_assignments(cells: tuple[str, ...]) -> list[dict[str, bool]]:
    return [
        dict(zip(cells, bits))
        for bits in itertools.product((False, True), repeat=len(cells))
    ]


class DatasetVerificationTests(unittest.TestCase):
    def test_layer_1_schema_and_clue_truth(self):
        """Layer 1: Verify UTF-8 parsing, schema, and clue truth under stored solution."""
        for filename in PUZZLE_FILES:
            with self.subTest(puzzle=filename):
                puzzle = load_puzzle(PUZZLES_DIR / filename)
                self.assertIn(puzzle.size, (3, 4))
                self.assertEqual(len(puzzle.cards), puzzle.size * puzzle.size)
                self.assertGreaterEqual(len(puzzle.initially_revealed), 1)

                names = [card.character.name for card in puzzle.cards]
                self.assertEqual(names, sorted(names))

                solution = {
                    card.character.cell: (card.hidden_status is Verdict.CRIMINAL)
                    for card in puzzle.cards
                }
                for card in puzzle.cards:
                    self.assertTrue(
                        evaluate_clue(card.hidden_clue, solution, puzzle.size),
                        f"Clue {card.hidden_clue.id} false in {filename}",
                    )

    def test_layer_2_full_clue_uniqueness(self):
        """Layer 2: Verify that full clue set yields exactly 1 model matching solution."""
        for filename in PUZZLE_FILES:
            with self.subTest(puzzle=filename):
                puzzle = load_puzzle(PUZZLES_DIR / filename)
                cells = tuple(card.character.cell for card in puzzle.cards)
                solution = {
                    card.character.cell: (card.hidden_status is Verdict.CRIMINAL)
                    for card in puzzle.cards
                }
                models = _all_assignments(cells)
                for card in puzzle.cards:
                    models = [
                        a for a in models
                        if evaluate_clue(card.hidden_clue, a, puzzle.size)
                    ]
                self.assertEqual(
                    len(models),
                    1,
                    f"Expected unique model for {filename}, found {len(models)}",
                )
                self.assertEqual(models[0], solution)

    def test_layer_3_sequential_solvability(self):
        """Layer 3: Verify step-by-step reveal loop has no guesswork or stuck states."""
        for filename in PUZZLE_FILES:
            with self.subTest(puzzle=filename):
                puzzle = load_puzzle(PUZZLES_DIR / filename)
                cells = tuple(card.character.cell for card in puzzle.cards)
                solution = {
                    card.character.cell: (card.hidden_status is Verdict.CRIMINAL)
                    for card in puzzle.cards
                }
                clues_by_cell = {card.character.cell: card.hidden_clue for card in puzzle.cards}

                cur_models = _all_assignments(cells)
                for init_cell in puzzle.initially_revealed:
                    cur_models = [
                        a for a in cur_models
                        if a[init_cell] == solution[init_cell]
                        and evaluate_clue(clues_by_cell[init_cell], a, puzzle.size)
                    ]

                revealed = list(puzzle.initially_revealed)
                while len(revealed) < len(cells):
                    forced = [
                        (c, next(iter({a[c] for a in cur_models})))
                        for c in cells
                        if c not in revealed and len({a[c] for a in cur_models}) == 1
                    ]
                    self.assertGreater(
                        len(forced),
                        0,
                        f"Stuck in {filename} with revealed={revealed}",
                    )
                    next_cell, next_val = forced[0]
                    revealed.append(next_cell)
                    cur_models = [
                        a for a in cur_models
                        if a[next_cell] == next_val
                        and evaluate_clue(clues_by_cell[next_cell], a, puzzle.size)
                    ]

                self.assertEqual(len(revealed), len(cells))

    def test_layer_3_integration_with_game_engine(self):
        """Verify GameEngine can play through each puzzle using public entailment classifier."""
        for filename in PUZZLE_FILES:
            with self.subTest(puzzle=filename):
                puzzle = load_puzzle(PUZZLES_DIR / filename)
                cells = tuple(card.character.cell for card in puzzle.cards)

                # Public classifier evaluating entailment over candidate assignments
                cached_models: list[dict[str, bool]] = _all_assignments(cells)
                evaluated_clues_count = 0
                evaluated_verdicts_count = 0

                def public_classifier(state: PublicState, *, caller=QueryCaller.ENGINE):
                    nonlocal cached_models, evaluated_clues_count, evaluated_verdicts_count
                    # Incremental filter of cached models based on new clues / verdicts
                    while evaluated_verdicts_count < len(state.known_verdicts):
                        c, v = state.known_verdicts[evaluated_verdicts_count]
                        cached_models = [
                            a for a in cached_models
                            if a[c] == (v is Verdict.CRIMINAL)
                        ]
                        evaluated_verdicts_count += 1

                    while evaluated_clues_count < len(state.revealed_clues):
                        clue = state.revealed_clues[evaluated_clues_count]
                        cached_models = [
                            a for a in cached_models
                            if evaluate_clue(clue, a, state.size)
                        ]
                        evaluated_clues_count += 1

                    if not cached_models:
                        return Classification(
                            False, (),
                            (SatQuery(caller, (), QueryOutcome.UNSAT, SolverStats()),)
                        )

                    known_dict = dict(state.known_verdicts)
                    verdicts = []
                    for c in cells:
                        if c not in known_dict:
                            vals = {a[c] for a in cached_models}
                            v = (
                                Verdict.CRIMINAL if vals == {True}
                                else Verdict.INNOCENT if vals == {False}
                                else Verdict.UNKNOWN
                            )
                            verdicts.append((c, v))

                    return Classification(
                        True,
                        tuple(verdicts),
                        (SatQuery(caller, (), QueryOutcome.SAT, SolverStats()),),
                    )

                engine = GameEngine(puzzle, classify_public=public_classifier)
                state = engine.public_state()
                self.assertEqual(len(state.known_verdicts), len(puzzle.initially_revealed))

                while len(engine.public_state().known_verdicts) < len(cells):
                    clf = public_classifier(engine.public_state(), caller=QueryCaller.ENGINE)
                    forced = [
                        (c, v) for c, v in clf.verdicts if v is not Verdict.UNKNOWN
                    ]
                    self.assertGreater(len(forced), 0, f"Stuck in engine execution for {filename}")
                    next_cell, next_verdict = forced[0]
                    result = engine.submit(next_cell, next_verdict)
                    self.assertEqual(result.status, SubmissionStatus.ACCEPTED)
                    self.assertIsNotNone(result.revealed_clue)

                final_state = engine.public_state()
                self.assertEqual(len(final_state.known_verdicts), len(cells))
                self.assertEqual(len(final_state.revealed_clues), len(cells))

                # Reset cache when testing engine restart
                cached_models = _all_assignments(cells)
                evaluated_clues_count = 0
                evaluated_verdicts_count = 0
                engine.restart()
                restarted_state = engine.public_state()
                self.assertEqual(
                    len(restarted_state.known_verdicts),
                    len(puzzle.initially_revealed),
                )


class LargeDatasetSatVerificationTests(unittest.TestCase):
    """Verify 5x5 puzzles using SAT/DPLL rather than 2^(N^2) brute-force enumeration."""

    def test_layer_1_5x5_schema_and_clue_truth(self):
        self.assertIn("puzzle_5x5_chain.json", LARGE_PUZZLE_FILES)
        for filename in LARGE_PUZZLE_FILES:
            with self.subTest(puzzle=filename):
                puzzle = load_puzzle(PUZZLES_DIR / filename)
                self.assertEqual(puzzle.size, 5)
                self.assertEqual(len(puzzle.cards), 25)
                self.assertEqual(len(puzzle.initially_revealed), 1)

                names = [card.character.name for card in puzzle.cards]
                self.assertEqual(len(set(names)), 25)
                self.assertEqual(names, sorted(names))

                solution = {
                    card.character.cell: (card.hidden_status is Verdict.CRIMINAL)
                    for card in puzzle.cards
                }
                for card in puzzle.cards:
                    self.assertTrue(
                        evaluate_clue(card.hidden_clue, solution, puzzle.size),
                        f"Clue {card.hidden_clue.id} false in {filename}",
                    )

    def test_5x5_chain_uses_same_different_and_nonredundant_fact_anchor(self):
        puzzle = load_puzzle(PUZZLES_DIR / "puzzle_5x5_chain.json")
        counts = Counter(card.hidden_clue.kind for card in puzzle.cards)
        self.assertEqual(
            dict(counts),
            {ClueType.SAME: 12, ClueType.DIFFERENT: 12, ClueType.FACT: 1},
        )
        without_fact = tuple(
            card.hidden_clue
            for card in puzzle.cards
            if card.hidden_clue.kind is not ClueType.FACT
        )
        report = check_uniqueness_detailed(
            encode_clues(without_fact, puzzle.size), timeout_seconds=5.0
        )
        self.assertIs(report.status, Uniqueness.MULTIPLE)

    def test_layer_2_5x5_full_clue_uniqueness_via_sat(self):
        self.assertIn("puzzle_5x5_chain.json", LARGE_PUZZLE_FILES)
        for filename in LARGE_PUZZLE_FILES:
            with self.subTest(puzzle=filename):
                puzzle = load_puzzle(PUZZLES_DIR / filename)
                clues = tuple(card.hidden_clue for card in puzzle.cards)
                full_cnf = encode_clues(clues, puzzle.size)
                report = check_uniqueness_detailed(full_cnf, timeout_seconds=5.0)

                self.assertIs(report.status, Uniqueness.UNIQUE)
                self.assertTrue(report.first.satisfiable)
                self.assertIsNotNone(report.first.assignment)

                expected_primary = {
                    cell_to_variable(card.character.cell, puzzle.size): (
                        card.hidden_status is Verdict.CRIMINAL
                    )
                    for card in puzzle.cards
                }
                actual_primary = {
                    var: report.first.assignment[var]
                    for var in range(1, puzzle.size * puzzle.size + 1)
                }
                self.assertEqual(actual_primary, expected_primary)
                self.assertIsNotNone(report.second)
                self.assertFalse(report.second.satisfiable)

    def test_layer_3_5x5_sequential_solvability_via_sat(self):
        self.assertIn("puzzle_5x5_chain.json", LARGE_PUZZLE_FILES)
        for filename in LARGE_PUZZLE_FILES:
            with self.subTest(puzzle=filename):
                puzzle = load_puzzle(PUZZLES_DIR / filename)
                agent = LogicAgent(sat_timeout_seconds=5.0)
                engine = GameEngine(puzzle, classify_public=agent.classify)
                controller = GameController(engine, agent, puzzle_id=puzzle.id)

                list(controller.iter_solve())

                self.assertIs(controller.trace.outcome, RunOutcome.SOLVED)
                self.assertEqual(len(controller.trace.steps), 24)
                final_state = engine.public_state()
                self.assertEqual(len(final_state.revealed_clues), 25)
                expected_verdicts = {
                    card.character.cell: card.hidden_status for card in puzzle.cards
                }
                self.assertEqual(dict(final_state.known_verdicts), expected_verdicts)

                engine.restart()
                restarted_state = engine.public_state()
                self.assertEqual(
                    tuple(cell for cell, _ in restarted_state.known_verdicts),
                    puzzle.initially_revealed,
                )
                self.assertEqual(
                    len(restarted_state.revealed_clues),
                    len(puzzle.initially_revealed),
                )


if __name__ == "__main__":
    unittest.main()
