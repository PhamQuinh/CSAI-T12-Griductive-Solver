"""Tests for the offline uniqueness check (blocking clause over primary vars only)."""
import unittest
from unittest.mock import patch

from support_clock import FakeClock
from griductive.core.errors import SolverTimeoutError
from griductive.logic import uniqueness as uniqueness_module
from griductive.logic.cnf import CNF
from griductive.logic.uniqueness import (
    Uniqueness, UniquenessTimeoutError, check_uniqueness, check_uniqueness_detailed)
from griductive.sat.dpll import SolverStats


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


class TestUniquenessTimeout(unittest.TestCase):
    """B-02: a timeout must not lose the results of calls that already finished."""

    def run_with_second_call_timing_out(self, cnf):
        """Real DPLL; time stands still for call 1, then runs 1 s per check in call 2."""
        clock = FakeClock(step=0.0)
        real_solve = uniqueness_module.solve
        calls = {"n": 0}

        def wrapped(c, assumptions=(), *, timeout_seconds=None):
            calls["n"] += 1
            if calls["n"] == 2:
                clock.step = 1.0
            return real_solve(c, assumptions, timeout_seconds=timeout_seconds)

        with patch("griductive.sat.dpll.perf_counter", clock), \
                patch.object(uniqueness_module, "solve", wrapped):
            return check_uniqueness_detailed(cnf, timeout_seconds=0.5)

    def test_first_sat_second_timeout_keeps_first_result(self):
        with self.assertRaises(UniquenessTimeoutError) as ctx:
            self.run_with_second_call_timing_out(make_cnf([(1, 2)], 2))
        err = ctx.exception
        self.assertIsInstance(err, SolverTimeoutError)
        self.assertEqual(len(err.completed_results), 1)
        first = err.completed_results[0]
        self.assertTrue(first.satisfiable)
        self.assertIsNotNone(first.assignment)
        self.assertIsInstance(err.stats, SolverStats)  # partial stats of call 2 only

    def test_error_stats_are_not_a_sum_of_both_calls(self):
        real_solve = uniqueness_module.solve
        calls = {"n": 0}

        def wrapped(c, assumptions=(), *, timeout_seconds=None):
            calls["n"] += 1
            if calls["n"] == 2:
                raise SolverTimeoutError(SolverStats(decisions=7, runtime_seconds=0.25))
            return real_solve(c, assumptions, timeout_seconds=timeout_seconds)

        with patch.object(uniqueness_module, "solve", wrapped):
            with self.assertRaises(UniquenessTimeoutError) as ctx:
                check_uniqueness_detailed(make_cnf([(1, 2)], 2))
        err = ctx.exception
        self.assertEqual(err.stats.decisions, 7)
        self.assertEqual(err.stats.runtime_seconds, 0.25)
        self.assertEqual(len(err.completed_results), 1)
        # first call's own stats are separate; the caller adds each exactly once
        self.assertIsNot(err.completed_results[0].stats, err.stats)

    def test_first_call_timeout_has_no_completed_results(self):
        with patch("griductive.sat.dpll.perf_counter", FakeClock(step=1.0)):
            with self.assertRaises(UniquenessTimeoutError) as ctx:
                check_uniqueness_detailed(make_cnf([(1, 2)], 2), timeout_seconds=0.5)
        self.assertEqual(ctx.exception.completed_results, ())
        self.assertIsInstance(ctx.exception.stats, SolverStats)

    def test_status_only_wrapper_propagates_the_timeout(self):
        real_solve = uniqueness_module.solve
        calls = {"n": 0}

        def wrapped(c, assumptions=(), *, timeout_seconds=None):
            calls["n"] += 1
            if calls["n"] == 2:
                raise SolverTimeoutError(SolverStats(decisions=3))
            return real_solve(c, assumptions, timeout_seconds=timeout_seconds)

        with patch.object(uniqueness_module, "solve", wrapped):
            with self.assertRaises(UniquenessTimeoutError) as ctx:
                check_uniqueness(make_cnf([(1, 2)], 2))
        self.assertEqual(len(ctx.exception.completed_results), 1)

    def test_no_timeout_still_returns_report(self):
        report = check_uniqueness_detailed(make_cnf([(1, 2)], 2), timeout_seconds=30)
        self.assertEqual(report.status, Uniqueness.MULTIPLE)


if __name__ == "__main__":
    unittest.main()