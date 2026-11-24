"""Unit and integration tests for CNF encoding and PARITY extension (Task C)."""

import itertools
import json
import unittest
from pathlib import Path

from griductive.agent.solver import LogicAgent
from griductive.agent.trace import RunOutcome
from griductive.application.controller import GameController
from griductive.core.errors import PuzzleValidationError
from griductive.core.models import (
    Character,
    Clue,
    ClueType,
    PublicState,
    Region,
    RegionType,
    Verdict,
)
from griductive.core.regions import resolve_region
from griductive.core.variables import cell_to_variable, ordered_cells
from griductive.game.engine import GameEngine
from griductive.game.loader import load_puzzle
from griductive.logic.cnf import CNF
from griductive.logic.encoder import (
    _encode_xor_gate,
    encode_clues,
    encode_public_state,
)
from griductive.logic.semantics import evaluate_clue

from support_agent import ExhaustiveSatOracle

ROOT = Path(__file__).resolve().parents[1]


def _cnf_models_over_primary(cnf: CNF, size: int) -> list[dict[str, bool]]:
    """Return all primary assignments (cell -> bool) that can be extended to satisfy cnf."""
    cells = ordered_cells(size)
    primary_models: list[dict[str, bool]] = []
    for p_bits in itertools.product((False, True), repeat=cnf.primary_count):
        base_assign = dict(enumerate(p_bits, 1))
        satisfied = False
        for aux_bits in itertools.product((False, True), repeat=cnf.auxiliary_count):
            full_assign = dict(base_assign)
            for idx, bit in enumerate(aux_bits, cnf.primary_count + 1):
                full_assign[idx] = bit

            def lit_true(lit: int) -> bool:
                val = full_assign[abs(lit)]
                return val if lit > 0 else not val

            if all(any(lit_true(lit) for lit in clause) for clause in cnf.clauses):
                satisfied = True
                break
        if satisfied:
            primary_models.append({cell: p_bits[i] for i, cell in enumerate(cells)})
    return primary_models


class EncoderEquivalenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.size = 3
        cls.cells = ordered_cells(cls.size)
        cls.all_assignments = [
            dict(zip(cls.cells, bits))
            for bits in itertools.product((False, True), repeat=9)
        ]

    def assert_clue_cnf_equivalent(self, clue: Clue):
        cnf = encode_clues((clue,), self.size)
        self.assertEqual(cnf.primary_count, 9)
        self.assertGreaterEqual(cnf.auxiliary_count, 0)
        semantic_models = [
            a for a in self.all_assignments if evaluate_clue(clue, a, self.size)
        ]
        cnf_models = _cnf_models_over_primary(cnf, self.size)
        self.assertEqual(
            cnf_models,
            semantic_models,
            f"CNF models do not match direct semantics for {clue}",
        )

    def test_shared_demo_initial_state_matches_acceptance_reference(self):
        puzzle = load_puzzle(ROOT / "data/puzzles/demo_3x3_chain.json")
        expected = json.loads(
            (ROOT / "tests/fixtures/demo_3x3_chain_expected.json").read_text(encoding="utf-8")
        )
        engine = GameEngine(puzzle, classify_public=lambda s, caller=None: None)
        state = engine.public_state()
        cnf = encode_public_state(state)

        self.assertEqual(cnf.primary_count, 9)
        self.assertEqual(cnf.auxiliary_count, 0)
        self.assertEqual(cnf.variable_count, 9)
        ref_clauses = {frozenset(c) for c in expected["initial_cnf_reference"]}
        self.assertEqual({frozenset(c) for c in cnf.clauses}, ref_clauses)
        self.assertEqual(len(cnf.clauses), len(expected["initial_cnf_reference"]))

    def test_fact_same_different_equivalence(self):
        clues = (
            Clue("f_crim", ClueType.FACT, people=("B2",), status=Verdict.CRIMINAL),
            Clue("f_inno", ClueType.FACT, people=("C3",), status=Verdict.INNOCENT),
            Clue("same", ClueType.SAME, people=("A1", "C3")),
            Clue("diff", ClueType.DIFFERENT, people=("B1", "A3")),
        )
        for clue in clues:
            with self.subTest(clue=clue.id):
                self.assert_clue_cnf_equivalent(clue)

    def test_counting_clues_equivalence_all_regions_and_k_boundaries(self):
        regions = (
            Region(RegionType.ROW, row=2),
            Region(RegionType.COLUMN, column="C"),
            Region(RegionType.NEIGHBORS, cells=("A1",)),  # 3 cells
            Region(RegionType.NEIGHBORS, cells=("B1",)),  # 5 cells
            Region(RegionType.EXPLICIT, cells=("A1", "B2", "C3", "A3")),  # 4 cells
            Region(RegionType.COMMON_NEIGHBORS, cells=("A1", "C1")),  # 2 cells
            Region(RegionType.COMMON_NEIGHBORS, cells=("A1", "C3")),  # 1 cell (B2)
        )
        for idx, region in enumerate(regions):
            region_size = len(resolve_region(region, self.size))
            for kind in (ClueType.EXACTLY, ClueType.AT_LEAST, ClueType.AT_MOST):
                # Exhaustive over every legal k, sized from the independent resolver.
                for k in range(region_size + 1):
                    clue = Clue(f"c_{idx}_{kind.value}_{k}", kind, region=region, k=k)
                    with self.subTest(clue=clue.id):
                        self.assert_clue_cnf_equivalent(clue)

    def test_xor_gate_truth_table(self):
        clauses = _encode_xor_gate(1, 2, 3)
        self.assertEqual(len(clauses), 4)
        for x, y, z in itertools.product((False, True), repeat=3):
            assign = {1: x, 2: y, 3: z}
            sat = all(
                any(assign[abs(lit)] if lit > 0 else not assign[abs(lit)] for lit in c)
                for c in clauses
            )
            self.assertEqual(sat, z == (x ^ y))

    def test_parity_equivalence_across_region_sizes(self):
        regions = (
            Region(RegionType.COMMON_NEIGHBORS, cells=("A1", "C3")),  # n=1
            Region(RegionType.COMMON_NEIGHBORS, cells=("A1", "C1")),  # n=2
            Region(RegionType.ROW, row=1),  # n=3
            Region(RegionType.EXPLICIT, cells=("A1", "B1", "A2", "B2")),  # n=4
            Region(RegionType.NEIGHBORS, cells=("B1",)),  # n=5
        )
        for idx, region in enumerate(regions):
            for odd in (False, True):
                clue = Clue(f"parity_{idx}_{odd}", ClueType.PARITY, region=region, odd=odd)
                with self.subTest(clue=clue.id):
                    self.assert_clue_cnf_equivalent(clue)

    def test_parity_empty_region_behavior(self):
        disjoint = Region(RegionType.COMMON_NEIGHBORS, cells=("A1", "D4"))
        even_cnf = encode_clues((Clue("p_even", ClueType.PARITY, region=disjoint, odd=False),), 4)
        odd_cnf = encode_clues((Clue("p_odd", ClueType.PARITY, region=disjoint, odd=True),), 4)

        self.assertEqual(even_cnf.clauses, ())
        self.assertEqual(even_cnf.auxiliary_count, 0)
        self.assertEqual(odd_cnf.clauses, ((),))
        self.assertEqual(odd_cnf.auxiliary_count, 0)

    def test_multiple_parity_clues_allocate_distinct_sequential_aux_ids(self):
        c1 = Clue("p1", ClueType.PARITY, region=Region(RegionType.ROW, row=1), odd=True)
        c2 = Clue("p2", ClueType.PARITY, region=Region(RegionType.COLUMN, column="A"), odd=False)
        c3 = Clue(
            "p3",
            ClueType.PARITY,
            region=Region(RegionType.EXPLICIT, cells=("A1", "B1", "C1", "A2")),
            odd=True,
        )
        cnf = encode_clues((c1, c2, c3), 3)
        # c1 (n=3) -> 1 aux (10); c2 (n=3) -> 1 aux (11); c3 (n=4) -> 2 aux (12, 13)
        self.assertEqual(cnf.primary_count, 9)
        self.assertEqual(cnf.auxiliary_count, 4)
        self.assertEqual(cnf.variable_count, 13)
        used_vars = {abs(lit) for clause in cnf.clauses for lit in clause}
        self.assertTrue({10, 11, 12, 13}.issubset(used_vars))

        # Check combined equivalence against direct semantics
        semantic_models = [
            a
            for a in self.all_assignments
            if evaluate_clue(c1, a, 3) and evaluate_clue(c2, a, 3) and evaluate_clue(c3, a, 3)
        ]
        self.assertEqual(_cnf_models_over_primary(cnf, 3), semantic_models)


class EncoderIntegrationAndValidationTests(unittest.TestCase):
    def test_encoder_with_test_oracle_solves_all_3x3_puzzles(self):
        # NOTE: this integration test uses the test-only ExhaustiveSatOracle,
        # NOT the project's DPLL. It checks Encoder+Agent+Engine+Controller
        # wiring only; DPLL integration is verified separately once Task B lands.
        for filename in (
            "demo_3x3_chain.json",
            "puzzle_3x3_counting.json",
            "puzzle_3x3_extensions.json",
        ):
            with self.subTest(puzzle=filename):
                puzzle = load_puzzle(ROOT / "data/puzzles" / filename)
                oracle = ExhaustiveSatOracle()
                agent = LogicAgent(encoder=encode_public_state, sat_solver=oracle)
                engine = GameEngine(puzzle, classify_public=agent.classify)
                controller = GameController(engine, agent, puzzle_id=puzzle.id)

                decisions = list(controller.iter_solve())
                self.assertEqual(controller.trace.outcome, RunOutcome.SOLVED)
                self.assertEqual(len(controller.trace.steps), 8)
                self.assertEqual(len(decisions), 9)

                expected_verdicts = {
                    card.character.cell: card.hidden_status for card in puzzle.cards
                }
                actual_verdicts = dict(engine.public_state().known_verdicts)
                self.assertEqual(actual_verdicts, expected_verdicts)

    def test_all_4x4_puzzles_encode_and_match_hidden_solution(self):
        for filename in (
            "puzzle_4x4_basic.json",
            "puzzle_4x4_mixed.json",
            "puzzle_4x4_extensions.json",
        ):
            with self.subTest(puzzle=filename):
                puzzle = load_puzzle(ROOT / "data/puzzles" / filename)
                engine = GameEngine(puzzle, classify_public=lambda s, caller=None: None)
                initial_cnf = encode_public_state(engine.public_state())
                self.assertEqual(initial_cnf.primary_count, 16)
                self.assertGreaterEqual(initial_cnf.auxiliary_count, 0)
                self.assertGreater(len(initial_cnf.clauses), 0)

                full_clues = tuple(card.hidden_clue for card in puzzle.cards)
                full_cnf = encode_clues(full_clues, puzzle.size)
                self.assertEqual(full_cnf.primary_count, 16)

                # Verify that the stored 4x4 solution satisfies the encoded CNF
                # (with unique auxiliary assignment for any PARITY XOR chains),
                # and that flipping any single character's status violates the CNF.
                base_assign = {
                    cell_to_variable(card.character.cell, puzzle.size):
                        (card.hidden_status is Verdict.CRIMINAL)
                    for card in puzzle.cards
                }
                self.assertEqual(set(base_assign), set(range(1, 17)))
                first_aux = full_cnf.primary_count + 1

                def can_satisfy_with_aux(primary_assign: dict[int, bool]) -> bool:
                    for aux_bits in itertools.product(
                        (False, True), repeat=full_cnf.auxiliary_count
                    ):
                        assign = dict(primary_assign)
                        for offset, bit in enumerate(aux_bits, first_aux):
                            assign[offset] = bit
                        if all(
                            any(
                                assign[abs(lit)] if lit > 0 else not assign[abs(lit)]
                                for lit in clause
                            )
                            for clause in full_cnf.clauses
                        ):
                            return True
                    return False

                self.assertTrue(can_satisfy_with_aux(base_assign))
                for var_id in range(1, 17):
                    flipped = dict(base_assign)
                    flipped[var_id] = not flipped[var_id]
                    self.assertFalse(
                        can_satisfy_with_aux(flipped),
                        f"Flipping var {var_id} in {filename} still satisfied full CNF",
                    )

    def test_encode_clues_and_public_state_validation_errors(self):
        valid_clue = Clue("c1", ClueType.FACT, people=("A1",), status=Verdict.CRIMINAL)

        with self.assertRaises(PuzzleValidationError):
            encode_clues([valid_clue], 3)
        with self.assertRaises(PuzzleValidationError):
            encode_clues((valid_clue,), 3, known_verdicts=[("A1", Verdict.CRIMINAL)])
        with self.assertRaises(PuzzleValidationError):
            encode_clues((valid_clue, valid_clue), 3)
        with self.assertRaises(PuzzleValidationError):
            encode_clues((valid_clue,), 3, known_verdicts=(("A1", Verdict.UNKNOWN),))
        with self.assertRaises(PuzzleValidationError):
            encode_clues(
                (valid_clue,),
                3,
                known_verdicts=(("A1", Verdict.CRIMINAL), ("A1", Verdict.INNOCENT)),
            )
        with self.assertRaises(TypeError):
            encode_public_state("not_a_public_state")

    def test_fact_and_known_verdict_require_real_verdict_enum(self):
        good = Clue("g", ClueType.FACT, people=("A1",), status=Verdict.CRIMINAL)
        self.assertEqual(encode_clues((good,), 1).clauses, ((1,),))
        good_inno = Clue("gi", ClueType.FACT, people=("A1",), status=Verdict.INNOCENT)
        self.assertEqual(encode_clues((good_inno,), 1).clauses, ((-1,),))
        for bad_status in ("CRIMINAL", "INNOCENT", "UNKNOWN", Verdict.UNKNOWN, None, True, 1):
            with self.subTest(status=bad_status):
                bad = Clue("bad", ClueType.FACT, people=("A1",), status=bad_status)
                with self.assertRaises(PuzzleValidationError):
                    encode_clues((bad,), 1)
        for bad_verdict in ("CRIMINAL", "INNOCENT", None, True):
            with self.subTest(known=bad_verdict):
                with self.assertRaises(PuzzleValidationError):
                    encode_clues((), 1, known_verdicts=(("A1", bad_verdict),))

    def test_counting_with_empty_region_for_every_kind(self):
        # COMMON_NEIGHBORS of two far-apart cells is empty on a 4x4 board.
        empty = Region(RegionType.COMMON_NEIGHBORS, cells=("A1", "D4"))
        self.assertEqual(resolve_region(empty, 4), ())
        for kind in (ClueType.EXACTLY, ClueType.AT_LEAST, ClueType.AT_MOST):
            with self.subTest(kind=kind):
                clue = Clue(f"e_{kind.value}", kind, region=empty, k=0)
                cnf = encode_clues((clue,), 4)
                self.assertEqual(cnf.clauses, ())
                self.assertEqual(cnf.auxiliary_count, 0)
                for bad_k in (1, -1):
                    with self.assertRaises(PuzzleValidationError):
                        encode_clues((Clue("x", kind, region=empty, k=bad_k),), 4)

    def test_combinatorial_encoding_has_explicit_size_limit(self):
        big = Region(RegionType.EXPLICIT, cells=tuple(ordered_cells(5)))  # 25 cells
        with self.assertRaises(PuzzleValidationError):
            encode_clues((Clue("big", ClueType.EXACTLY, region=big, k=12),), 5)
        # Small/boundary counts on the same region stay cheap and are allowed.
        cnf = encode_clues((Clue("ok", ClueType.AT_MOST, region=big, k=0),), 5)
        self.assertEqual(len(cnf.clauses), 25)

    def test_5x5_counting_and_parity_encoding_counts_and_aux_separation(self):
        c_row = Clue("c_row", ClueType.EXACTLY, region=Region(RegionType.ROW, row=2), k=2)
        c_par_col = Clue("c_par_col", ClueType.PARITY, region=Region(RegionType.COLUMN, column="C"), odd=False)
        c_par_cn = Clue(
            "c_par_cn",
            ClueType.PARITY,
            region=Region(RegionType.COMMON_NEIGHBORS, cells=("A2", "C2")),
            odd=False,
        )
        cnf = encode_clues((c_row, c_par_col, c_par_cn), 5, known_verdicts=(("A1", Verdict.INNOCENT),))
        # primary_count = 25; aux = 3 (for 5-cell column parity) + 1 (for 3-cell common neighbors parity) = 4
        # clauses = 1 (known verdict) + 15 (C(5,4)+C(5,3)) + 14 (4*3+2) + 6 (4*1+2) = 36
        self.assertEqual(cnf.primary_count, 25)
        self.assertEqual(cnf.auxiliary_count, 4)
        self.assertEqual(cnf.variable_count, 29)
        self.assertEqual(len(cnf.clauses), 36)
        used_vars = {abs(lit) for clause in cnf.clauses for lit in clause}
        self.assertTrue({26, 27, 28, 29}.issubset(used_vars))


if __name__ == "__main__":
    unittest.main()
