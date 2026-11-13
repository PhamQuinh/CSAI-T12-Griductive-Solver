"""Standalone tests for the DPLL solver (no game, no Encoder)."""
import itertools
import math
import random
import unittest
from unittest.mock import patch

from support_clock import FakeClock
from griductive.core.errors import SolverTimeoutError
from griductive.logic.cnf import CNF
from griductive.sat.dpll import SatResult, SolverStats, solve


def make_cnf(clauses, primary, auxiliary=0):
    return CNF(tuple(tuple(c) for c in clauses), primary, auxiliary)


def holds(clauses, model):
    return all(any(model[abs(l)] == (l > 0) for l in c) for c in clauses)


def brute_force_sat(clauses, n, units=()):
    for bits in itertools.product([False, True], repeat=n):
        model = dict(zip(range(1, n + 1), bits))
        if all(model[abs(u)] == (u > 0) for u in units) and holds(clauses, model):
            return True
    return False


def pigeonhole(pigeons, holes):
    var = lambda p, h: p * holes + h + 1
    clauses = [[var(p, h) for h in range(holes)] for p in range(pigeons)]
    for h in range(holes):
        for p1, p2 in itertools.combinations(range(pigeons), 2):
            clauses.append([-var(p1, h), -var(p2, h)])
    return make_cnf(clauses, pigeons * holes)


class TestSolve(unittest.TestCase):
    def test_empty_cnf_is_sat_with_complete_model(self):
        res = solve(make_cnf([], 3, 2))
        self.assertTrue(res.satisfiable)
        self.assertEqual(set(res.assignment), {1, 2, 3, 4, 5})

    def test_empty_clause_is_unsat_without_model(self):
        res = solve(make_cnf([()], 2))
        self.assertFalse(res.satisfiable)
        self.assertIsNone(res.assignment)

    def test_spec_example(self):
        kb = make_cnf([(1, 2), (-1, 2)], 2)
        self.assertFalse(solve(kb, (-2,)).satisfiable)   # B forced CRIMINAL
        self.assertTrue(solve(kb, (2,)).satisfiable)
        self.assertTrue(solve(kb, (1,)).satisfiable)     # A stays UNKNOWN
        self.assertTrue(solve(kb, (-1,)).satisfiable)

    def test_demo_3x3_first_snapshot_gate(self):
        # (-1) and (1 or 2) and (-1 or -2), primary_count = 9 (A7 gate)
        kb = make_cnf([(-1,), (1, 2), (-1, -2)], 9)
        self.assertTrue(solve(kb).satisfiable)
        self.assertFalse(solve(kb, (-2,)).satisfiable)   # B1 is CRIMINAL
        for v in range(3, 10):                            # other cells UNKNOWN
            self.assertTrue(solve(kb, (v,)).satisfiable)
            self.assertTrue(solve(kb, (-v,)).satisfiable)

    def test_matches_brute_force_with_complete_models(self):
        rng = random.Random(2024)
        for _ in range(2000):
            primary, aux = rng.randint(1, 5), rng.randint(0, 3)
            n = primary + aux
            clauses = [[rng.randint(1, n) * rng.choice([1, -1])
                        for _ in range(rng.randint(1, 3))]
                       for _ in range(rng.randint(0, 12))]
            res = solve(make_cnf(clauses, primary, aux))
            self.assertEqual(res.satisfiable, brute_force_sat(clauses, n), clauses)
            if res.satisfiable:
                self.assertEqual(set(res.assignment), set(range(1, n + 1)))
                self.assertTrue(holds(clauses, res.assignment), clauses)
            else:
                self.assertIsNone(res.assignment)

    def test_assumptions_match_brute_force(self):
        rng = random.Random(99)
        for _ in range(1500):
            n = rng.randint(2, 6)
            clauses = [[rng.randint(1, n) * rng.choice([1, -1])
                        for _ in range(rng.randint(1, 3))]
                       for _ in range(rng.randint(0, 9))]
            assume = tuple(rng.randint(1, n) * rng.choice([1, -1])
                           for _ in range(rng.randint(0, 3)))
            res = solve(make_cnf(clauses, n), assume)
            self.assertEqual(res.satisfiable, brute_force_sat(clauses, n, assume))
            if res.satisfiable:
                self.assertTrue(all(res.assignment[abs(a)] == (a > 0) for a in assume))

    def test_contradictory_assumptions(self):
        self.assertFalse(solve(make_cnf([(1, 2)], 2), (1, -1)).satisfiable)

    def test_assumptions_are_not_retained(self):
        kb = make_cnf([(1, 2)], 2)
        self.assertFalse(solve(kb, (-1, -2)).satisfiable)
        self.assertTrue(solve(kb).satisfiable)

    def test_input_cnf_is_not_modified(self):
        kb = make_cnf([(1, 2), (-1, 3), (-2, -3)], 3)
        before = (kb.clauses, kb.primary_count, kb.auxiliary_count)
        solve(kb, (-3,))
        self.assertEqual((kb.clauses, kb.primary_count, kb.auxiliary_count), before)

    def test_duplicate_literals_and_tautologies(self):
        self.assertTrue(solve(make_cnf([(1, 1), (2, -2)], 2)).satisfiable)
        self.assertFalse(solve(make_cnf([(1, 1), (-1, -1)], 1)).satisfiable)

    def test_branching_and_backtracking_are_counted(self):
        res = solve(pigeonhole(4, 3))
        self.assertFalse(res.satisfiable)
        self.assertGreater(res.stats.decisions, 0)
        self.assertGreater(res.stats.backtracks, 0)
        self.assertGreater(res.stats.propagations, 0)
        self.assertGreaterEqual(res.stats.runtime_seconds, 0.0)

    def test_deterministic_stats_and_model(self):
        kb = pigeonhole(3, 3)
        a, b = solve(kb), solve(kb)
        self.assertEqual(a.assignment, b.assignment)
        self.assertEqual((a.stats.decisions, a.stats.propagations, a.stats.backtracks),
                         (b.stats.decisions, b.stats.propagations, b.stats.backtracks))

    def test_invalid_input_raises_value_error(self):
        with self.assertRaises(ValueError):
            solve(make_cnf([(0,)], 1))
        with self.assertRaises(ValueError):
            solve(make_cnf([(3,)], 2))
        with self.assertRaises(ValueError):
            solve(make_cnf([(1,)], -1))
        with self.assertRaises(ValueError):
            solve(make_cnf([(1,)], 1), (2,))
        with self.assertRaises(ValueError):
            solve(make_cnf([(1,)], 1), (0,))
        with self.assertRaises(ValueError):
            solve(make_cnf([(True,)], 1))
        with self.assertRaises(ValueError):
            solve("not a cnf")

    def test_nonpositive_timeout_raises_value_error(self):
        kb = make_cnf([(1,)], 1)
        for bad in (0, -1, -0.5, math.nan, True, "1"):
            with self.subTest(timeout=bad):
                with self.assertRaises(ValueError):
                    solve(kb, timeout_seconds=bad)

    def test_timeout_raises_with_partial_stats_and_is_not_unsat(self):
        with self.assertRaises(SolverTimeoutError) as ctx:
            solve(pigeonhole(8, 7), timeout_seconds=1e-9)
        self.assertIsInstance(ctx.exception.stats, SolverStats)
        self.assertGreaterEqual(ctx.exception.stats.runtime_seconds, 0.0)

    def test_call_after_timeout_is_clean(self):
        with self.assertRaises(SolverTimeoutError):
            solve(pigeonhole(8, 7), timeout_seconds=1e-9)
        res = solve(make_cnf([(1, 2)], 2))
        self.assertTrue(res.satisfiable)

    def test_generous_timeout_does_not_fire(self):
        self.assertFalse(solve(pigeonhole(4, 3), timeout_seconds=30).satisfiable)

    def test_result_types(self):
        res = solve(make_cnf([(1,)], 1))
        self.assertIsInstance(res, SatResult)
        self.assertIsInstance(res.stats, SolverStats)


class TestCountingConventions(unittest.TestCase):
    """Examples from experiments/README.md."""

    @staticmethod
    def counts(res):
        return (res.stats.decisions, res.stats.propagations, res.stats.backtracks)

    def test_first_branch_fails_second_succeeds(self):
        # 1=True conflicts after forcing 2 and -2; 1=False satisfies everything.
        res = solve(make_cnf([(-1, 2), (-1, -2)], 2))
        self.assertTrue(res.satisfiable)
        self.assertEqual(res.stats.decisions, 2)
        self.assertEqual(res.stats.backtracks, 1)
        self.assertEqual(res.stats.propagations, 1)

    def test_both_branches_fail(self):
        res = solve(make_cnf([(-1, 2), (-1, -2), (1, 3), (1, -3)], 3))
        self.assertFalse(res.satisfiable)
        self.assertEqual(res.stats.decisions, 2)
        self.assertEqual(res.stats.backtracks, 2)

    def test_assumptions_are_not_counted(self):
        res = solve(make_cnf([(1, 2)], 2), (1,))
        self.assertTrue(res.satisfiable)
        self.assertEqual(self.counts(res), (0, 0, 0))

    def test_unit_clause_in_cnf_counts_as_propagation(self):
        self.assertEqual(self.counts(solve(make_cnf([(1,)], 1))), (0, 1, 0))
        # assumption -1 turns (1, 2) into the unit clause (2)
        res = solve(make_cnf([(1, 2)], 2), (-1,))
        self.assertEqual(self.counts(res), (0, 1, 0))

    def test_filling_free_variables_is_not_a_decision(self):
        res = solve(make_cnf([], 3))
        self.assertTrue(res.satisfiable)
        self.assertEqual(self.counts(res), (0, 0, 0))

    def test_runtime_is_measured_from_entering_solve(self):
        res = solve(make_cnf([(1,)], 1))
        self.assertGreater(res.stats.runtime_seconds, 0.0)


class TestDeadlineOnEveryPath(unittest.TestCase):
    """B-01: no SAT/UNSAT result may be returned after the deadline has passed.

    A FakeClock advancing 1 s per perf_counter call with a 0.5 s timeout means the
    deadline is already over at the first check, so every path must raise.
    """

    def expired(self):
        return patch("griductive.sat.dpll.perf_counter", FakeClock(step=1.0))

    def test_empty_clause_path_raises_instead_of_unsat(self):
        with self.expired(), self.assertRaises(SolverTimeoutError):
            solve(make_cnf([()], 1), timeout_seconds=0.5)

    def test_contradictory_assumptions_raise_instead_of_unsat(self):
        with self.expired(), self.assertRaises(SolverTimeoutError):
            solve(make_cnf([(1, 2)], 2), (1, -1), timeout_seconds=0.5)

    def test_conflict_while_applying_assumptions_raises(self):
        with self.expired(), self.assertRaises(SolverTimeoutError):
            solve(make_cnf([(1,)], 1), (-1,), timeout_seconds=0.5)

    def test_trivially_satisfiable_formula_raises(self):
        with self.expired(), self.assertRaises(SolverTimeoutError):
            solve(make_cnf([], 3), timeout_seconds=0.5)

    def test_long_pre_search_loops_check_deadline_periodically(self):
        # 100k tautologies then an empty clause: the old code returned UNSAT after
        # normalization without ever checking the deadline.
        cnf = make_cnf([(1, -1)] * 100_000 + [()], 1)
        clock = FakeClock(step=0.001)
        with patch("griductive.sat.dpll.perf_counter", clock):
            with self.assertRaises(SolverTimeoutError) as ctx:
                solve(cnf, timeout_seconds=0.05)
        self.assertGreater(ctx.exception.stats.runtime_seconds, 0.0)

    def test_partial_stats_belong_to_this_call(self):
        with self.expired(), self.assertRaises(SolverTimeoutError) as ctx:
            solve(pigeonhole(4, 3), timeout_seconds=0.5)
        self.assertIsInstance(ctx.exception.stats, SolverStats)

    def test_deadline_expires_during_model_completion(self):
        clock = FakeClock()

        def model_variables(*args):
            for variable in range(*args):
                yield variable
            # Search and every prior deadline check completed within budget.
            clock.now = 2.0

        with patch("griductive.sat.dpll.perf_counter", clock), \
                patch("griductive.sat.dpll.range", model_variables, create=True):
            with self.assertRaises(SolverTimeoutError) as ctx:
                solve(make_cnf([], 2, 1), timeout_seconds=1.0)
        self.assertEqual(ctx.exception.stats.runtime_seconds, 2.0)
        self.assertEqual((ctx.exception.stats.decisions,
                          ctx.exception.stats.propagations,
                          ctx.exception.stats.backtracks), (0, 0, 0))

    def test_large_model_checks_deadline_before_finishing_all_variables(self):
        clock = FakeClock()
        visited = []

        def model_variables(*args):
            for variable in range(*args):
                visited.append(variable)
                yield variable
                clock.now = 2.0

        with patch("griductive.sat.dpll.perf_counter", clock), \
                patch("griductive.sat.dpll.range", model_variables, create=True):
            with self.assertRaises(SolverTimeoutError):
                solve(make_cnf([], 8_192), timeout_seconds=1.0)
        self.assertGreater(len(visited), 0)
        self.assertLess(len(visited), 8_192)

    def test_result_is_returned_when_deadline_has_not_passed(self):
        with patch("griductive.sat.dpll.perf_counter", FakeClock(step=0.0)):
            res = solve(make_cnf([()], 1), timeout_seconds=1.0)
        self.assertFalse(res.satisfiable)

    def test_invalid_input_is_still_value_error_not_timeout(self):
        with patch("griductive.sat.dpll.perf_counter", FakeClock(step=0.0)):
            with self.assertRaises(ValueError):
                solve(make_cnf([(3,)], 2), timeout_seconds=1.0)


if __name__ == "__main__":
    unittest.main()
