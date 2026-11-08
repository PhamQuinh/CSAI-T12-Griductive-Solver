"""Unit tests for region resolution and validation (Task D)."""

import unittest

from griductive.core.errors import PuzzleValidationError
from griductive.core.models import Region, RegionType
from griductive.core.regions import resolve_region


class RegionResolutionTests(unittest.TestCase):
    def test_row_resolution_returns_cells_in_row_major_order(self):
        region = Region(RegionType.ROW, row=2)
        cells = resolve_region(region, 3)
        self.assertEqual(cells, ("A2", "B2", "C2"))

    def test_column_resolution_returns_cells_in_row_major_order(self):
        region = Region(RegionType.COLUMN, column="B")
        cells = resolve_region(region, 3)
        self.assertEqual(cells, ("B1", "B2", "B3"))

    def test_neighbors_center_has_eight_cells_in_row_major_order(self):
        region = Region(RegionType.NEIGHBORS, cells=("B2",))
        cells = resolve_region(region, 3)
        expected = ("A1", "B1", "C1", "A2", "C2", "A3", "B3", "C3")
        self.assertEqual(cells, expected)

    def test_neighbors_corner_has_three_cells(self):
        region = Region(RegionType.NEIGHBORS, cells=("A1",))
        cells = resolve_region(region, 3)
        self.assertEqual(cells, ("B1", "A2", "B2"))

    def test_neighbors_edge_has_five_cells(self):
        region = Region(RegionType.NEIGHBORS, cells=("B1",))
        cells = resolve_region(region, 3)
        self.assertEqual(cells, ("A1", "C1", "A2", "B2", "C2"))

    def test_explicit_sorts_cells_to_row_major_order(self):
        region = Region(RegionType.EXPLICIT, cells=("C3", "A1", "B2", "A2"))
        cells = resolve_region(region, 3)
        self.assertEqual(cells, ("A1", "A2", "B2", "C3"))

    def test_common_neighbors_finds_intersection_in_row_major_order(self):
        region = Region(RegionType.COMMON_NEIGHBORS, cells=("A1", "C1"))
        cells = resolve_region(region, 3)
        self.assertEqual(cells, ("B1", "B2"))

    def test_common_neighbors_disjoint_returns_empty_tuple(self):
        region = Region(RegionType.COMMON_NEIGHBORS, cells=("A1", "D4"))
        cells = resolve_region(region, 4)
        self.assertEqual(cells, ())


class RegionValidationTests(unittest.TestCase):
    def test_invalid_size_raises_puzzle_validation_error(self):
        for invalid_size in (0, -1, 27, 3.5, "3", True, None):
            with self.subTest(size=invalid_size):
                with self.assertRaises(PuzzleValidationError):
                    resolve_region(Region(RegionType.ROW, row=1), invalid_size)

    def test_invalid_region_type_or_not_region(self):
        with self.assertRaises(PuzzleValidationError):
            resolve_region(None, 3)
        with self.assertRaises(PuzzleValidationError):
            resolve_region(Region("INVALID_TYPE"), 3)

    def test_non_tuple_cells_raises_puzzle_validation_error(self):
        for bad_cells in (["A1"], "A1", {"A1"}, 123):
            with self.subTest(cells=bad_cells):
                with self.assertRaises(PuzzleValidationError):
                    resolve_region(Region(RegionType.EXPLICIT, cells=bad_cells), 3)

    def test_row_validation_errors(self):
        for row in (0, 4, -1, 10, True, False, 1.5, "1", None):
            with self.subTest(row=row):
                with self.assertRaises(PuzzleValidationError):
                    resolve_region(Region(RegionType.ROW, row=row), 3)
        with self.assertRaises(PuzzleValidationError):
            resolve_region(Region(RegionType.ROW, row=1, column="A"), 3)
        with self.assertRaises(PuzzleValidationError):
            resolve_region(Region(RegionType.ROW, row=1, cells=("A1",)), 3)

    def test_column_validation_errors(self):
        for col in ("D", "Z", "AA", "a", "b", 1, True, None):
            with self.subTest(col=col):
                with self.assertRaises(PuzzleValidationError):
                    resolve_region(Region(RegionType.COLUMN, column=col), 3)
        with self.assertRaises(PuzzleValidationError):
            resolve_region(Region(RegionType.COLUMN, column="A", row=1), 3)
        with self.assertRaises(PuzzleValidationError):
            resolve_region(Region(RegionType.COLUMN, column="A", cells=("A1",)), 3)

    def test_neighbors_validation_errors(self):
        with self.assertRaises(PuzzleValidationError):
            resolve_region(Region(RegionType.NEIGHBORS, cells=()), 3)
        with self.assertRaises(PuzzleValidationError):
            resolve_region(Region(RegionType.NEIGHBORS, cells=("A1", "B1")), 3)
        with self.assertRaises(PuzzleValidationError):
            resolve_region(Region(RegionType.NEIGHBORS, cells=("D1",)), 3)
        with self.assertRaises(PuzzleValidationError):
            resolve_region(Region(RegionType.NEIGHBORS, cells=("invalid",)), 3)
        with self.assertRaises(PuzzleValidationError):
            resolve_region(Region(RegionType.NEIGHBORS, cells=("A1",), row=1), 3)
        with self.assertRaises(PuzzleValidationError):
            resolve_region(Region(RegionType.NEIGHBORS, cells=("A1",), column="A"), 3)

    def test_explicit_validation_errors(self):
        with self.assertRaises(PuzzleValidationError):
            resolve_region(Region(RegionType.EXPLICIT, cells=()), 3)
        with self.assertRaises(PuzzleValidationError):
            resolve_region(Region(RegionType.EXPLICIT, cells=("A1", "A1")), 3)
        with self.assertRaises(PuzzleValidationError):
            resolve_region(Region(RegionType.EXPLICIT, cells=("A1", "D1")), 3)
        with self.assertRaises(PuzzleValidationError):
            resolve_region(Region(RegionType.EXPLICIT, cells=["A1", "B1"]), 3)
        with self.assertRaises(PuzzleValidationError):
            resolve_region(Region(RegionType.EXPLICIT, cells=("A1",), row=1), 3)

    def test_common_neighbors_validation_errors(self):
        with self.assertRaises(PuzzleValidationError):
            resolve_region(Region(RegionType.COMMON_NEIGHBORS, cells=("A1",)), 3)
        with self.assertRaises(PuzzleValidationError):
            resolve_region(Region(RegionType.COMMON_NEIGHBORS, cells=("A1", "B1", "C1")), 3)
        with self.assertRaises(PuzzleValidationError):
            resolve_region(Region(RegionType.COMMON_NEIGHBORS, cells=("A1", "A1")), 3)
        with self.assertRaises(PuzzleValidationError):
            resolve_region(Region(RegionType.COMMON_NEIGHBORS, cells=("A1", "D1")), 3)
        with self.assertRaises(PuzzleValidationError):
            resolve_region(Region(RegionType.COMMON_NEIGHBORS, cells=("A1", "B1"), row=1), 3)


if __name__ == "__main__":
    unittest.main()
