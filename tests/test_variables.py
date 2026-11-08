"""Check the shared coordinate convention independently of encoder/solver."""

import json
import unittest
from pathlib import Path

from griductive.core.errors import PuzzleValidationError
from griductive.core.variables import cell_to_variable, ordered_cells, variable_to_cell


class VariableMappingTests(unittest.TestCase):
    def test_agrees_with_shared_acceptance_reference(self):
        root = Path(__file__).resolve().parents[1]
        expected = json.loads(
            (root / "tests/fixtures/demo_3x3_chain_expected.json").read_text(encoding="utf-8")
        )["variable_map"]
        self.assertEqual(ordered_cells(3), tuple(expected))
        self.assertEqual({cell: cell_to_variable(cell, 3) for cell in expected}, expected)
        self.assertEqual([variable_to_cell(i, 3) for i in range(1, 10)], list(expected))

    def test_required_board_sizes_are_bijective_and_row_major(self):
        for size in (3, 4, 5):
            with self.subTest(size=size):
                cells = ordered_cells(size)
                self.assertEqual(len(cells), size * size)
                self.assertEqual(len(set(cells)), size * size)
                self.assertEqual(cells[:size], tuple(f"{col}1" for col in "ABCDE"[:size]))
                self.assertEqual(cells[size], "A2")
                ids = [cell_to_variable(cell, size) for cell in cells]
                self.assertEqual(ids, list(range(1, size * size + 1)))
                self.assertEqual(tuple(variable_to_cell(i, size) for i in ids), cells)

    def test_single_letter_size_boundaries(self):
        self.assertEqual(ordered_cells(1), ("A1",))
        self.assertEqual(cell_to_variable("A1", 1), 1)
        self.assertEqual(variable_to_cell(1, 1), "A1")
        self.assertEqual(ordered_cells(26)[-1], "Z26")
        self.assertEqual(cell_to_variable("Z26", 26), 676)
        self.assertEqual(variable_to_cell(676, 26), "Z26")

    def test_invalid_sizes_do_not_silently_coerce(self):
        for size in (0, -1, 27, True, False, 3.0, "3", None):
            for function, args in ((ordered_cells, (size,)),
                                   (cell_to_variable, ("A1", size)),
                                   (variable_to_cell, (1, size))):
                with self.subTest(size=size, function=function.__name__):
                    with self.assertRaises(PuzzleValidationError):
                        function(*args)

    def test_invalid_cells_are_not_normalized_or_wrapped(self):
        for cell in ("", "a1", " A1", "A1 ", "A1\n", "A0", "A01", "AA1",
                     "A-1", "1A", "D1", "C4", "Z99", "A999999999999999999",
                     None, True, 1):
            with self.subTest(cell=cell):
                with self.assertRaises(PuzzleValidationError):
                    cell_to_variable(cell, 3)

    def test_inverse_rejects_literals_auxiliary_ids_and_nonintegers(self):
        for variable in (0, -1, -9, 10, 100, True, False, 1.0, "1", None):
            with self.subTest(variable=variable):
                with self.assertRaises(PuzzleValidationError):
                    variable_to_cell(variable, 3)


if __name__ == "__main__":
    unittest.main()
