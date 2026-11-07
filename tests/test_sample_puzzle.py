"""An independent exhaustive oracle for the shared fixture, not the real solver.

Only evaluates the four clue forms used by this fixture. It deliberately does
not call the unfinished loader, encoder, DPLL, agent, or engine.
"""

import itertools
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def clue_true(clue, assignment):
    kind = clue["kind"]
    if kind == "FACT":
        return assignment[clue["people"][0]] == (clue["status"] == "CRIMINAL")
    if kind in ("SAME", "DIFFERENT"):
        a, b = clue["people"]
        same = assignment[a] == assignment[b]
        return same if kind == "SAME" else not same
    if kind == "EXACTLY" and clue["region"]["kind"] == "EXPLICIT":
        return sum(assignment[c] for c in clue["region"]["cells"]) == clue["k"]
    raise AssertionError(f"The fixture oracle does not support: {clue}")


class SharedPuzzleTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.puzzle = json.loads((ROOT / "data/puzzles/demo_3x3_chain.json").read_text(encoding="utf-8"))
        cls.expected = json.loads((ROOT / "tests/fixtures/demo_3x3_chain_expected.json").read_text(encoding="utf-8"))
        cls.cards = {c["character"]["cell"]: c for c in cls.puzzle["cards"]}
        cls.cells = list(cls.cards)
        cls.assignments = [dict(zip(cls.cells, bits)) for bits in itertools.product((False, True), repeat=9)]

    def models(self, revealed):
        return [a for a in self.assignments if all(
            a[cell] == (self.cards[cell]["hidden_status"] == "CRIMINAL")
            and clue_true(self.cards[cell]["hidden_clue"], a)
            for cell in revealed
        )]

    def test_board_and_reference(self):
        cells = [f"{col}{row}" for row in range(1, 4) for col in "ABC"]
        self.assertEqual(self.puzzle["size"], 3)
        self.assertEqual(len(self.puzzle["cards"]), 9)
        self.assertEqual(self.cells, cells)
        self.assertEqual(self.puzzle["initially_revealed"], ["A1"])
        self.assertEqual(self.expected["variable_map"], {c: i for i, c in enumerate(cells, 1)})
        names = [self.cards[c]["character"]["name"] for c in cells]
        self.assertEqual(names, sorted(names))
        self.assertEqual(len({c["hidden_clue"]["id"] for c in self.cards.values()}), 9)
        for card in self.cards.values():
            self.assertIn(card["hidden_status"], ("CRIMINAL", "INNOCENT"))

    def test_all_clues_true_and_full_clue_set_unique(self):
        stored = {c: self.cards[c]["hidden_status"] == "CRIMINAL" for c in self.cells}
        full = [card["hidden_clue"] for card in self.cards.values()]
        self.assertTrue(all(clue_true(c, stored) for c in full))
        # No stored labels or initial givens are used to filter these models.
        full_models = [a for a in self.assignments if all(clue_true(c, a) for c in full)]
        self.assertEqual(len(full_models), self.expected["full_clue_solution_count"])
        self.assertEqual(full_models, [stored])

    def test_initial_entailments_and_reference_cnf(self):
        models = self.models(["A1"])
        self.assertGreater(len(models), 1)
        actual = {}
        for cell in self.cells[1:]:
            values = {a[cell] for a in models}
            actual[cell] = "UNKNOWN" if len(values) > 1 else ("CRIMINAL" if True in values else "INNOCENT")
        self.assertEqual(actual, self.expected["initial_classification"])
        self.assertFalse(any(not a["B1"] for a in models))
        self.assertEqual({a["C1"] for a in models}, {False, True})
        for a in self.assignments:
            def literal_true(lit):
                value = a[self.cells[abs(lit) - 1]]
                return value if lit > 0 else not value
            cnf_true = all(any(literal_true(lit) for lit in clause)
                           for clause in self.expected["initial_cnf_reference"])
            self.assertEqual(cnf_true, a in models)

    def test_public_reveal_chain(self):
        revealed = list(self.puzzle["initially_revealed"])
        actual = []
        while len(revealed) < len(self.cells):
            models = self.models(revealed)
            self.assertTrue(models, "Public knowledge became inconsistent")
            forced = [c for c in self.cells if c not in revealed and len({a[c] for a in models}) == 1]
            self.assertTrue(forced, "The shared fixture is stuck")
            cell = forced[0]
            verdict = "CRIMINAL" if models[0][cell] else "INNOCENT"
            actual.append({"cell": cell, "verdict": verdict,
                           "revealed_clue_id": self.cards[cell]["hidden_clue"]["id"]})
            revealed.append(cell)
        self.assertEqual(actual, self.expected["expected_reveals"])
        self.assertEqual(len(actual), 8)


if __name__ == "__main__":
    unittest.main()
