"""Unit tests for direct clue semantic evaluation and validation (Task C)."""

import unittest

from griductive.core.errors import PuzzleValidationError
from griductive.core.models import Clue, ClueType, Region, RegionType, Verdict
from griductive.core.variables import ordered_cells
from griductive.logic.semantics import evaluate_clue


def make_assignment(size: int, criminals: tuple[str, ...] = ()) -> dict[str, bool]:
    criminal_set = set(criminals)
    return {cell: (cell in criminal_set) for cell in ordered_cells(size)}


class SemanticsEvaluationTests(unittest.TestCase):
    def test_fact_clue_evaluation(self):
        a = make_assignment(3, ("B1",))
        c_crim = Clue("c1", ClueType.FACT, people=("B1",), status=Verdict.CRIMINAL)
        c_inno = Clue("c2", ClueType.FACT, people=("B1",), status=Verdict.INNOCENT)
        self.assertTrue(evaluate_clue(c_crim, a, 3))
        self.assertFalse(evaluate_clue(c_inno, a, 3))

    def test_same_and_different_clue_evaluation(self):
        a = make_assignment(3, ("A1", "B1"))
        same_true = Clue("c1", ClueType.SAME, people=("A1", "B1"))
        same_false = Clue("c2", ClueType.SAME, people=("A1", "C1"))
        diff_true = Clue("c3", ClueType.DIFFERENT, people=("A1", "C1"))
        diff_false = Clue("c4", ClueType.DIFFERENT, people=("A1", "B1"))

        self.assertTrue(evaluate_clue(same_true, a, 3))
        self.assertFalse(evaluate_clue(same_false, a, 3))
        self.assertTrue(evaluate_clue(diff_true, a, 3))
        self.assertFalse(evaluate_clue(diff_false, a, 3))

    def test_counting_clues_and_boundary_k(self):
        a = make_assignment(3, ("A1", "C1"))
        row1 = Region(RegionType.ROW, row=1)
        row2 = Region(RegionType.ROW, row=2)

        self.assertTrue(evaluate_clue(Clue("c1", ClueType.EXACTLY, region=row1, k=2), a, 3))
        self.assertFalse(evaluate_clue(Clue("c2", ClueType.EXACTLY, region=row1, k=1), a, 3))
        self.assertTrue(evaluate_clue(Clue("c3", ClueType.AT_LEAST, region=row1, k=2), a, 3))
        self.assertTrue(evaluate_clue(Clue("c4", ClueType.AT_LEAST, region=row1, k=0), a, 3))
        self.assertFalse(evaluate_clue(Clue("c5", ClueType.AT_LEAST, region=row1, k=3), a, 3))
        self.assertTrue(evaluate_clue(Clue("c6", ClueType.AT_MOST, region=row1, k=2), a, 3))
        self.assertTrue(evaluate_clue(Clue("c7", ClueType.AT_MOST, region=row1, k=3), a, 3))
        self.assertFalse(evaluate_clue(Clue("c8", ClueType.AT_MOST, region=row1, k=1), a, 3))

        # Boundary k=0 on all-innocent row
        self.assertTrue(evaluate_clue(Clue("c9", ClueType.EXACTLY, region=row2, k=0), a, 3))
        self.assertTrue(evaluate_clue(Clue("c10", ClueType.AT_MOST, region=row2, k=0), a, 3))

        # Boundary k=n on all-criminal explicit region
        exp = Region(RegionType.EXPLICIT, cells=("A1", "C1"))
        self.assertTrue(evaluate_clue(Clue("c11", ClueType.EXACTLY, region=exp, k=2), a, 3))
        self.assertTrue(evaluate_clue(Clue("c12", ClueType.AT_LEAST, region=exp, k=2), a, 3))

    def test_parity_clue_evaluation_including_empty_region(self):
        a = make_assignment(4, ("A1", "B1", "C1"))
        row1 = Region(RegionType.ROW, row=1)  # 3 criminals -> odd
        row2 = Region(RegionType.ROW, row=2)  # 0 criminals -> even
        disjoint = Region(RegionType.COMMON_NEIGHBORS, cells=("A1", "D4"))  # 0 cells -> 0 criminals (even)

        self.assertTrue(evaluate_clue(Clue("p1", ClueType.PARITY, region=row1, odd=True), a, 4))
        self.assertFalse(evaluate_clue(Clue("p2", ClueType.PARITY, region=row1, odd=False), a, 4))
        self.assertTrue(evaluate_clue(Clue("p3", ClueType.PARITY, region=row2, odd=False), a, 4))
        self.assertFalse(evaluate_clue(Clue("p4", ClueType.PARITY, region=row2, odd=True), a, 4))
        self.assertTrue(evaluate_clue(Clue("p5", ClueType.PARITY, region=disjoint, odd=False), a, 4))
        self.assertFalse(evaluate_clue(Clue("p6", ClueType.PARITY, region=disjoint, odd=True), a, 4))

    def test_counting_clues_with_empty_region(self):
        a = make_assignment(4, ("A1", "B1", "C1"))
        empty = Region(RegionType.COMMON_NEIGHBORS, cells=("A1", "D4"))
        for kind in (ClueType.EXACTLY, ClueType.AT_LEAST, ClueType.AT_MOST):
            with self.subTest(kind=kind):
                self.assertTrue(evaluate_clue(Clue("e", kind, region=empty, k=0), a, 4))
                for bad_k in (1, -1):
                    with self.assertRaises(PuzzleValidationError):
                        evaluate_clue(Clue("e", kind, region=empty, k=bad_k), a, 4)

    def test_fact_status_must_be_real_verdict_enum(self):
        a = make_assignment(3, ("A1",))
        for bad_status in ("CRIMINAL", "INNOCENT", "UNKNOWN", Verdict.UNKNOWN, None, True, 1):
            with self.subTest(status=bad_status):
                bad = Clue("bad", ClueType.FACT, people=("A1",), status=bad_status)
                with self.assertRaises(PuzzleValidationError):
                    evaluate_clue(bad, a, 3)
        self.assertTrue(evaluate_clue(
            Clue("ok1", ClueType.FACT, people=("A1",), status=Verdict.CRIMINAL), a, 3))
        self.assertFalse(evaluate_clue(
            Clue("ok2", ClueType.FACT, people=("A1",), status=Verdict.INNOCENT), a, 3))


class SemanticsValidationTests(unittest.TestCase):
    def setUp(self):
        self.assignment = make_assignment(3, ("A1",))
        self.row1 = Region(RegionType.ROW, row=1)

    def test_invalid_size_or_clue_object_rejected(self):
        valid_clue = Clue("c1", ClueType.FACT, people=("A1",), status=Verdict.CRIMINAL)
        for bad_size in (0, -1, 27, True, False, 3.5, "3", None):
            with self.subTest(size=bad_size):
                with self.assertRaises(PuzzleValidationError):
                    evaluate_clue(valid_clue, self.assignment, bad_size)

        with self.assertRaises(PuzzleValidationError):
            evaluate_clue(None, self.assignment, 3)
        with self.assertRaises(PuzzleValidationError):
            evaluate_clue(Clue("", ClueType.FACT, people=("A1",), status=Verdict.CRIMINAL), self.assignment, 3)
        with self.assertRaises(PuzzleValidationError):
            evaluate_clue(Clue("c1", "FACT", people=("A1",), status=Verdict.CRIMINAL), self.assignment, 3)
        with self.assertRaises(PuzzleValidationError):
            evaluate_clue(Clue("c1", ClueType.FACT, people=["A1"], status=Verdict.CRIMINAL), self.assignment, 3)

    def test_invalid_assignment_rejected(self):
        clue = Clue("c1", ClueType.FACT, people=("A1",), status=Verdict.CRIMINAL)
        with self.assertRaises(TypeError):
            evaluate_clue(clue, ["A1"], 3)

        incomplete = dict(self.assignment)
        del incomplete["C3"]
        with self.assertRaises(PuzzleValidationError):
            evaluate_clue(clue, incomplete, 3)

        extra = dict(self.assignment)
        extra["D1"] = True
        with self.assertRaises(PuzzleValidationError):
            evaluate_clue(clue, extra, 3)

        non_bool = dict(self.assignment)
        non_bool["A1"] = 1
        with self.assertRaises(PuzzleValidationError):
            evaluate_clue(clue, non_bool, 3)

    def test_fact_same_different_validation_errors(self):
        bad_clues = (
            Clue("c1", ClueType.FACT, people=(), status=Verdict.CRIMINAL),
            Clue("c2", ClueType.FACT, people=("A1", "B1"), status=Verdict.CRIMINAL),
            Clue("c3", ClueType.FACT, people=("A1",), status=Verdict.UNKNOWN),
            Clue("c4", ClueType.FACT, people=("D1",), status=Verdict.CRIMINAL),
            Clue("c5", ClueType.FACT, people=("A1",), status=Verdict.CRIMINAL, k=1),
            Clue("c6", ClueType.SAME, people=("A1",)),
            Clue("c7", ClueType.SAME, people=("A1", "A1")),
            Clue("c8", ClueType.DIFFERENT, people=("A1", "D1")),
            Clue("c9", ClueType.DIFFERENT, people=("A1", "B1"), status=Verdict.CRIMINAL),
            Clue("c10", ClueType.SAME, people=("A1", "B1"), odd=True),
        )
        for bad in bad_clues:
            with self.subTest(clue=bad.id):
                with self.assertRaises(PuzzleValidationError):
                    evaluate_clue(bad, self.assignment, 3)

    def test_counting_and_parity_validation_errors(self):
        bad_clues = (
            Clue("c1", ClueType.EXACTLY, region=None, k=1),
            Clue("c2", ClueType.EXACTLY, region=self.row1, k=None),
            Clue("c3", ClueType.EXACTLY, region=self.row1, k=True),
            Clue("c4", ClueType.EXACTLY, region=self.row1, k=-1),
            Clue("c5", ClueType.EXACTLY, region=self.row1, k=4),
            Clue("c6", ClueType.AT_LEAST, region=self.row1, k=1, odd=False),
            Clue("c7", ClueType.AT_MOST, region=self.row1, k=1, people=("A1",)),
            Clue("c8", ClueType.PARITY, region=None, odd=True),
            Clue("c9", ClueType.PARITY, region=self.row1, odd=None),
            Clue("c10", ClueType.PARITY, region=self.row1, odd=1),
            Clue("c11", ClueType.PARITY, region=self.row1, odd=True, k=1),
            Clue("c12", ClueType.PARITY, region=self.row1, odd=True, people=("A1",)),
        )
        for bad in bad_clues:
            with self.subTest(clue=bad.id):
                with self.assertRaises(PuzzleValidationError):
                    evaluate_clue(bad, self.assignment, 3)


if __name__ == "__main__":
    unittest.main()
