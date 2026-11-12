"""Tests for the offline uniqueness check (blocking clause over primary vars only)."""
import unittest

from griductive.logic.cnf import CNF
from griductive.logic.uniqueness import (
    Uniqueness, check_uniqueness, check_uniqueness_detailed)


def make_cnf(clauses, primary, auxiliary=0):
    return CNF(tuple(tuple(c) for c in clauses), primary, auxiliary)


class TestUniqueness(unittest.TestCase):
    def test_no_solution(self):
        self.assertEqual(check_uniqueness(make_cnf([(1,), (-1,)], 1)), Uniqueness.NO_SOLUTION)

    def test_unique(self):
        self.assertEqual(check_uniqueness(make_cnf([(1,), (-2,)], 2)), Uniqueness.UNIQUE)

    def test_multiple(self):
        self.assertEqual(check_uniqueness(make_cnf([(1, 2)], 2)), Uniqueness.MULTIPLE)

    def test_unconstrained_primary_variable_means_multiple(self):
        self.assertEqual(check_uniqueness(make_cnf([(1,)], 2)), Uniqueness.MULTIPLE)

    def test_free_auxiliary_variable_does_not_cause_multiple(self):
        kb = make_cnf([(1,), (-2,)], 2, auxiliary=1)  # variable 3 is free
        self.assertEqual(check_uniqueness(kb), Uniqueness.UNIQUE)

    def test_no_primary_variables_and_sat_is_unique(self):
        self.assertEqual(check_uniqueness(make_cnf([], 0)), Uniqueness.UNIQUE)

    def test_detailed_report_exposes_both_sat_calls(self):
        report = check_uniqueness_detailed(make_cnf([(1, 2)], 2))
        self.assertEqual(report.status, Uniqueness.MULTIPLE)
        self.assertTrue(report.first.satisfiable)
        self.assertTrue(report.second.satisfiable)
        self.assertNotEqual(report.first.assignment, report.second.assignment)

    def test_detailed_report_without_solution_has_one_call(self):
        report = check_uniqueness_detailed(make_cnf([(1,), (-1,)], 1))
        self.assertEqual(report.status, Uniqueness.NO_SOLUTION)
        self.assertIsNone(report.second)

    def test_input_cnf_is_not_modified(self):
        kb = make_cnf([(1, 2)], 2)
        before = kb.clauses
        check_uniqueness(kb)
        self.assertEqual(kb.clauses, before)

    def test_demo_3x3_first_snapshot_is_not_unique_with_only_public_clues(self):
        kb = make_cnf([(-1,), (1, 2), (-1, -2)], 9)
        self.assertEqual(check_uniqueness(kb), Uniqueness.MULTIPLE)


if __name__ == "__main__":
    unittest.main()