"""Unit tests for puzzle loading and schema/semantic validation (Task D)."""

import json
import tempfile
import unittest
from pathlib import Path

from griductive.core.errors import PuzzleValidationError
from griductive.core.models import ClueType, Verdict
from griductive.game.loader import load_puzzle
from griductive.game.models import Puzzle

ROOT = Path(__file__).resolve().parents[1]


class LoaderTests(unittest.TestCase):
    def test_load_demo_puzzle_success(self):
        path = ROOT / "data/puzzles/demo_3x3_chain.json"
        puzzle = load_puzzle(path)
        self.assertIsInstance(puzzle, Puzzle)
        self.assertEqual(puzzle.id, "demo_3x3_chain")
        self.assertEqual(puzzle.size, 3)
        self.assertEqual(len(puzzle.cards), 9)
        self.assertEqual(puzzle.initially_revealed, ("A1",))

        self.assertIsInstance(puzzle.cards, tuple)
        self.assertIsInstance(puzzle.initially_revealed, tuple)

        card_a1 = puzzle.cards[0]
        self.assertEqual(card_a1.character.cell, "A1")
        self.assertEqual(card_a1.character.name, "Abel")
        self.assertEqual(card_a1.hidden_status, Verdict.INNOCENT)
        self.assertEqual(card_a1.hidden_clue.id, "clue_A1")
        self.assertEqual(card_a1.hidden_clue.kind, ClueType.EXACTLY)
        self.assertEqual(card_a1.hidden_clue.k, 1)

    def test_invalid_path_type_raises_type_error(self):
        with self.assertRaises(TypeError):
            load_puzzle(12345)

    def test_file_not_found_raises_standard_os_error(self):
        with self.assertRaises(FileNotFoundError):
            load_puzzle(ROOT / "data/puzzles/non_existent.json")

    def test_malformed_json_raises_puzzle_validation_error(self):
        with tempfile.NamedTemporaryFile("w", encoding="utf-8", delete=False) as f:
            f.write("{invalid json:}")
            temp_path = Path(f.name)
        try:
            with self.assertRaises(PuzzleValidationError):
                load_puzzle(temp_path)
        finally:
            temp_path.unlink()

    def test_missing_or_extra_root_keys(self):
        valid = json.loads((ROOT / "data/puzzles/demo_3x3_chain.json").read_text(encoding="utf-8"))

        bad = dict(valid)
        del bad["id"]
        with tempfile.NamedTemporaryFile("w", encoding="utf-8", delete=False) as f:
            json.dump(bad, f)
            temp_path = Path(f.name)
        try:
            with self.assertRaises(PuzzleValidationError):
                load_puzzle(temp_path)
        finally:
            temp_path.unlink()

        bad = dict(valid)
        bad["extra_key"] = 123
        with tempfile.NamedTemporaryFile("w", encoding="utf-8", delete=False) as f:
            json.dump(bad, f)
            temp_path = Path(f.name)
        try:
            with self.assertRaises(PuzzleValidationError):
                load_puzzle(temp_path)
        finally:
            temp_path.unlink()

    def test_invalid_board_size(self):
        valid = json.loads((ROOT / "data/puzzles/demo_3x3_chain.json").read_text(encoding="utf-8"))
        for bad_size in (0, -1, 27, 3.5, True, False, "3"):
            bad = dict(valid)
            bad["size"] = bad_size
            with tempfile.NamedTemporaryFile("w", encoding="utf-8", delete=False) as f:
                json.dump(bad, f)
                temp_path = Path(f.name)
            try:
                with self.assertRaises(PuzzleValidationError):
                    load_puzzle(temp_path)
            finally:
                temp_path.unlink()

    def test_incomplete_cards_list(self):
        valid = json.loads((ROOT / "data/puzzles/demo_3x3_chain.json").read_text(encoding="utf-8"))
        bad = dict(valid)
        bad["cards"] = valid["cards"][:8]
        with tempfile.NamedTemporaryFile("w", encoding="utf-8", delete=False) as f:
            json.dump(bad, f)
            temp_path = Path(f.name)
        try:
            with self.assertRaises(PuzzleValidationError):
                load_puzzle(temp_path)
        finally:
            temp_path.unlink()

    def test_cards_not_in_row_major_order(self):
        valid = json.loads((ROOT / "data/puzzles/demo_3x3_chain.json").read_text(encoding="utf-8"))
        bad = dict(valid)
        bad["cards"] = list(valid["cards"])
        bad["cards"][0], bad["cards"][1] = bad["cards"][1], bad["cards"][0]
        with tempfile.NamedTemporaryFile("w", encoding="utf-8", delete=False) as f:
            json.dump(bad, f)
            temp_path = Path(f.name)
        try:
            with self.assertRaises(PuzzleValidationError):
                load_puzzle(temp_path)
        finally:
            temp_path.unlink()

    def test_names_not_alphabetical_or_duplicate(self):
        valid = json.loads((ROOT / "data/puzzles/demo_3x3_chain.json").read_text(encoding="utf-8"))

        bad = json.loads(json.dumps(valid))
        bad["cards"][0]["character"]["name"] = "Zack"
        with tempfile.NamedTemporaryFile("w", encoding="utf-8", delete=False) as f:
            json.dump(bad, f)
            temp_path = Path(f.name)
        try:
            with self.assertRaises(PuzzleValidationError):
                load_puzzle(temp_path)
        finally:
            temp_path.unlink()

        # Duplicate name
        bad = json.loads(json.dumps(valid))
        bad["cards"][1]["character"]["name"] = bad["cards"][0]["character"]["name"]
        with tempfile.NamedTemporaryFile("w", encoding="utf-8", delete=False) as f:
            json.dump(bad, f)
            temp_path = Path(f.name)
        try:
            with self.assertRaises(PuzzleValidationError):
                load_puzzle(temp_path)
        finally:
            temp_path.unlink()

    def test_unknown_hidden_status_is_rejected(self):
        valid = json.loads((ROOT / "data/puzzles/demo_3x3_chain.json").read_text(encoding="utf-8"))
        bad = json.loads(json.dumps(valid))
        bad["cards"][0]["hidden_status"] = "UNKNOWN"
        with tempfile.NamedTemporaryFile("w", encoding="utf-8", delete=False) as f:
            json.dump(bad, f)
            temp_path = Path(f.name)
        try:
            with self.assertRaises(PuzzleValidationError):
                load_puzzle(temp_path)
        finally:
            temp_path.unlink()

    def test_clue_false_under_hidden_solution_is_rejected(self):
        valid = json.loads((ROOT / "data/puzzles/demo_3x3_chain.json").read_text(encoding="utf-8"))
        bad = json.loads(json.dumps(valid))
        bad["cards"][8]["hidden_clue"]["status"] = "CRIMINAL"
        with tempfile.NamedTemporaryFile("w", encoding="utf-8", delete=False) as f:
            json.dump(bad, f)
            temp_path = Path(f.name)
        try:
            with self.assertRaises(PuzzleValidationError):
                load_puzzle(temp_path)
        finally:
            temp_path.unlink()

    def test_duplicate_clue_id_is_rejected(self):
        valid = json.loads((ROOT / "data/puzzles/demo_3x3_chain.json").read_text(encoding="utf-8"))
        bad = json.loads(json.dumps(valid))
        bad["cards"][1]["hidden_clue"]["id"] = "clue_A1"
        with tempfile.NamedTemporaryFile("w", encoding="utf-8", delete=False) as f:
            json.dump(bad, f)
            temp_path = Path(f.name)
        try:
            with self.assertRaises(PuzzleValidationError):
                load_puzzle(temp_path)
        finally:
            temp_path.unlink()

    def test_boolean_or_invalid_k_and_odd_rejected(self):
        valid = json.loads((ROOT / "data/puzzles/demo_3x3_chain.json").read_text(encoding="utf-8"))

        bad = json.loads(json.dumps(valid))
        bad["cards"][0]["hidden_clue"]["k"] = True
        with tempfile.NamedTemporaryFile("w", encoding="utf-8", delete=False) as f:
            json.dump(bad, f)
            temp_path = Path(f.name)
        try:
            with self.assertRaises(PuzzleValidationError):
                load_puzzle(temp_path)
        finally:
            temp_path.unlink()

    def test_invalid_person_in_people_rejected(self):
        valid = json.loads((ROOT / "data/puzzles/demo_3x3_chain.json").read_text(encoding="utf-8"))
        bad = json.loads(json.dumps(valid))
        bad["cards"][1]["hidden_clue"]["people"] = ["B1", "Z99"]
        with tempfile.NamedTemporaryFile("w", encoding="utf-8", delete=False) as f:
            json.dump(bad, f)
            temp_path = Path(f.name)
        try:
            with self.assertRaises(PuzzleValidationError):
                load_puzzle(temp_path)
        finally:
            temp_path.unlink()

    def test_initially_revealed_validation_errors(self):
        valid = json.loads((ROOT / "data/puzzles/demo_3x3_chain.json").read_text(encoding="utf-8"))

        bad = dict(valid)
        bad["initially_revealed"] = []
        with tempfile.NamedTemporaryFile("w", encoding="utf-8", delete=False) as f:
            json.dump(bad, f)
            temp_path = Path(f.name)
        try:
            with self.assertRaises(PuzzleValidationError):
                load_puzzle(temp_path)
        finally:
            temp_path.unlink()

        bad = dict(valid)
        bad["initially_revealed"] = ["A1", "A1"]
        with tempfile.NamedTemporaryFile("w", encoding="utf-8", delete=False) as f:
            json.dump(bad, f)
            temp_path = Path(f.name)
        try:
            with self.assertRaises(PuzzleValidationError):
                load_puzzle(temp_path)
        finally:
            temp_path.unlink()

        bad = dict(valid)
        bad["initially_revealed"] = ["D1"]
        with tempfile.NamedTemporaryFile("w", encoding="utf-8", delete=False) as f:
            json.dump(bad, f)
            temp_path = Path(f.name)
        try:
            with self.assertRaises(PuzzleValidationError):
                load_puzzle(temp_path)
        finally:
            temp_path.unlink()


if __name__ == "__main__":
    unittest.main()
