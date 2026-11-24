"""Unit and integration tests for the Task D experiment runner and uniqueness profiler."""

from __future__ import annotations

from contextlib import redirect_stderr, redirect_stdout
import csv
from dataclasses import replace
from datetime import datetime
import io
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from experiments.runner import (
    CSV_FIELDNAMES,
    UNIQUENESS_CSV_FIELDNAMES,
    measure_uniqueness,
    UniquenessRow,
    main as runner_main,
    run_experiment_suite,
    run_puzzle_path,
    run_single_puzzle,
)
from griductive.core.errors import SolverTimeoutError
from griductive.core.models import Clue, ClueType, Verdict
from griductive.game.loader import load_puzzle
from griductive.logic.cnf import CNF, Literal
from griductive.logic.uniqueness import UniquenessTimeoutError
from griductive.sat.dpll import SatResult, SolverStats, solve
from support_clock import FakeClock

PUZZLES_DIR = ROOT / "data" / "puzzles"
DEMO_PATH = PUZZLES_DIR / "demo_3x3_chain.json"


class ExperimentRunnerTests(unittest.TestCase):
    def test_single_puzzle_metrics_match_trace_without_double_counting(self):
        puzzle = load_puzzle(DEMO_PATH)
        result = run_single_puzzle(puzzle, configuration="baseline")
        row = result.row
        trace = result.trace

        self.assertIsNotNone(trace)
        self.assertIsNone(result.error)
        self.assertEqual(row.puzzle_id, "demo_3x3_chain")
        self.assertEqual(row.size, 3)
        self.assertEqual(row.configuration, "baseline")
        self.assertEqual(row.outcome, "SOLVED")
        self.assertEqual(row.primary_variables, 9)
        self.assertEqual(row.peak_auxiliary_variables, 0)
        self.assertEqual(row.initial_clauses, 3)
        self.assertEqual(row.peak_clauses, 26)
        self.assertEqual(row.deduction_steps, 8)
        self.assertEqual(row.sat_calls, 161)

        all_queries = [q for step in trace.steps for q in step.queries] + list(
            trace.final_queries
        )
        self.assertEqual(row.sat_calls, len(all_queries))
        self.assertEqual(row.decisions, sum(q.stats.decisions for q in all_queries))
        self.assertEqual(row.propagations, sum(q.stats.propagations for q in all_queries))
        self.assertEqual(row.backtracks, sum(q.stats.backtracks for q in all_queries))
        self.assertIsNotNone(row.runtime_seconds)
        self.assertGreaterEqual(row.runtime_seconds, 0.0)

    def test_parity_extension_puzzle_tracks_auxiliary_variables(self):
        puzzle = load_puzzle(PUZZLES_DIR / "puzzle_3x3_extensions.json")
        result = run_single_puzzle(puzzle, configuration="extensions")
        row = result.row

        self.assertEqual(row.outcome, "SOLVED")
        self.assertEqual(row.primary_variables, 9)
        self.assertEqual(row.peak_auxiliary_variables, 3)
        self.assertEqual(row.initial_clauses, 2)
        self.assertEqual(row.deduction_steps, 8)
        self.assertEqual(row.sat_calls, 161)

    def test_5x5_chain_puzzle_metrics_and_uniqueness(self):
        puzzle = load_puzzle(PUZZLES_DIR / "puzzle_5x5_chain.json")
        result = run_single_puzzle(
            puzzle, configuration="default", sat_timeout_seconds=5.0
        )
        row = result.row

        self.assertIsNone(result.error)
        self.assertEqual(row.outcome, "SOLVED")
        self.assertEqual(row.size, 5)
        self.assertEqual(row.primary_variables, 25)
        self.assertEqual(row.peak_auxiliary_variables, 0)
        self.assertEqual(row.initial_clauses, 3)
        self.assertEqual(row.peak_clauses, 74)
        self.assertEqual(row.deduction_steps, 24)
        self.assertEqual(row.sat_calls, 1249)
        self.assertEqual(row.decisions, 0)
        self.assertEqual(row.backtracks, 0)

        u_row = measure_uniqueness(puzzle, sat_timeout_seconds=5.0)
        self.assertEqual(u_row.status, "UNIQUE")
        self.assertEqual(u_row.primary_variables, 25)
        self.assertEqual(u_row.auxiliary_variables, 0)
        self.assertEqual(u_row.full_clue_clauses, 49)
        self.assertEqual(u_row.sat_calls, 2)

    def test_per_call_timeout_counts_partial_stats_once(self):
        puzzle = load_puzzle(DEMO_PATH)
        call_count = 0

        def failing_on_third_call(
            cnf: CNF,
            assumptions: tuple[Literal, ...] = (),
            *,
            timeout_seconds: float | None = None,
        ) -> SatResult:
            nonlocal call_count
            call_count += 1
            if call_count == 3:
                raise SolverTimeoutError(SolverStats(decisions=5, propagations=7, backtracks=2, runtime_seconds=0.12))
            return SatResult(True, {v: False for v in range(1, cnf.variable_count + 1)}, SolverStats(decisions=1, propagations=2, backtracks=0, runtime_seconds=0.01))

        result = run_single_puzzle(
            puzzle,
            configuration="timeout-test",
            sat_timeout_seconds=0.5,
            sat_solver=failing_on_third_call,
        )
        row = result.row
        self.assertEqual(row.outcome, "TIMEOUT")
        self.assertIsNotNone(result.error)
        self.assertEqual(result.error.outcome, "TIMEOUT")
        self.assertEqual(row.sat_calls, 3)
        # 2 completed calls (1 decision, 2 propagations each) + 1 timeout call (5 decisions, 7 propagations, 2 backtracks)
        self.assertEqual(row.decisions, 1 + 1 + 5)
        self.assertEqual(row.propagations, 2 + 2 + 7)
        self.assertEqual(row.backtracks, 0 + 0 + 2)
        self.assertEqual(row.deduction_steps, 0)
        self.assertEqual(row.initial_clauses, 3)

    def test_run_timeout_passes_remaining_time_and_stops_when_expired(self):
        puzzle = load_puzzle(DEMO_PATH)
        clock = FakeClock(step=0.0)
        clock.now = 100.0
        observed_timeouts: list[float | None] = []

        def tracking_solver(
            cnf: CNF,
            assumptions: tuple[Literal, ...] = (),
            *,
            timeout_seconds: float | None = None,
        ) -> SatResult:
            observed_timeouts.append(timeout_seconds)
            clock.now += 0.4
            return solve(cnf, assumptions, timeout_seconds=timeout_seconds)

        result = run_single_puzzle(
            puzzle,
            configuration="run-budget",
            sat_timeout_seconds=2.0,
            run_timeout_seconds=1.0,
            sat_solver=tracking_solver,
            clock=clock,
        )
        self.assertEqual(result.row.outcome, "TIMEOUT")
        self.assertEqual(len(observed_timeouts), 3)
        self.assertAlmostEqual(observed_timeouts[0], 1.0)
        self.assertAlmostEqual(observed_timeouts[1], 0.6)
        self.assertAlmostEqual(observed_timeouts[2], 0.2)
        # The fourth request expires before DPLL, so no fourth SAT query/call is recorded.
        self.assertEqual(result.row.sat_calls, 3)
        self.assertEqual(len(result.trace.final_queries), 3)

    def test_run_budget_expired_after_encoding_does_not_invent_sat_call(self):
        from griductive.logic.encoder import encode_public_state

        puzzle = load_puzzle(DEMO_PATH)
        clock = FakeClock()
        actual_calls = []

        def encoder(state):
            cnf = encode_public_state(state)
            clock.now = 2.0
            return cnf

        def solver(cnf, assumptions=(), *, timeout_seconds=None):
            actual_calls.append(assumptions)
            return solve(cnf, assumptions, timeout_seconds=timeout_seconds)

        result = run_single_puzzle(
            puzzle, encoder=encoder, sat_solver=solver, clock=clock,
            run_timeout_seconds=1.0,
        )
        self.assertEqual(actual_calls, [])
        self.assertEqual(result.row.outcome, "TIMEOUT")
        self.assertEqual(result.row.sat_calls, 0)
        self.assertEqual(result.row.decisions, 0)
        self.assertEqual(result.row.deduction_steps, 0)
        self.assertEqual(result.trace.final_queries, ())
        self.assertIn("before", result.error.message)

    def test_uniqueness_failures_are_recorded_and_replace_stale_output(self):
        paths = sorted(PUZZLES_DIR.glob("*.json"))[:3]
        real_measure = measure_uniqueness
        for failed in ({0}, {1}, {0, 1, 2}):
            with self.subTest(failed=failed), TemporaryDirectory() as tmp:
                out = Path(tmp)
                uniqueness = out / "uniqueness.csv"
                uniqueness.write_text("STALE FROM OLD RUN", encoding="utf-8")
                calls = []

                def measure(puzzle, **kwargs):
                    index = len(calls)
                    calls.append(puzzle.id)
                    if index in failed:
                        raise RuntimeError("injected offline failure")
                    return real_measure(puzzle, **kwargs)

                with patch("experiments.runner.measure_uniqueness", side_effect=measure):
                    results, metadata = run_experiment_suite(
                        paths, out_dir=out, uniqueness_csv_path=uniqueness,
                    )
                self.assertTrue(all(r.row.outcome == "SOLVED" for r in results))
                self.assertEqual(len(metadata.errors), len(failed))
                self.assertTrue(all("uniqueness" in e.message.lower() for e in metadata.errors))
                with uniqueness.open(encoding="utf-8", newline="") as handle:
                    rows = list(csv.DictReader(handle))
                self.assertEqual(len(rows), 3)
                for i, row in enumerate(rows):
                    self.assertEqual(row["status"], "ERROR" if i in failed else "UNIQUE")
                    if i in failed:
                        self.assertEqual(row["sat_calls"], "")
                        self.assertEqual(row["solver_runtime_seconds"], "")

    def test_cli_fails_when_requested_uniqueness_fails(self):
        with TemporaryDirectory() as tmp, redirect_stdout(io.StringIO()), \
                redirect_stderr(io.StringIO()) as stderr:
            out = Path(tmp)
            with patch("experiments.runner.measure_uniqueness",
                       side_effect=RuntimeError("offline failure")):
                code = runner_main([
                    "--puzzles", str(DEMO_PATH), "--out-dir", str(out),
                    "--uniqueness-out", str(out / "uniqueness.csv"),
                ])
            self.assertEqual(code, 1)
            self.assertIn("Offline uniqueness failed", stderr.getvalue())
            metadata = json.loads((out / "run_metadata.json").read_text(encoding="utf-8"))
            self.assertEqual(len(metadata["errors"]), 1)

    def test_budget_expiry_in_engine_keeps_agent_queries_without_reveal(self):
        from griductive.logic.encoder import encode_public_state

        puzzle = load_puzzle(DEMO_PATH)
        clock = FakeClock()
        builds, actual_calls = [], []

        def encoder(state):
            builds.append(state)
            cnf = encode_public_state(state)
            if len(builds) == 2:  # Engine verifying the first forced verdict.
                clock.now = 2.0
            return cnf

        def solver(cnf, assumptions=(), *, timeout_seconds=None):
            actual_calls.append(assumptions)
            return solve(cnf, assumptions, timeout_seconds=timeout_seconds)

        result = run_single_puzzle(
            puzzle, encoder=encoder, sat_solver=solver, clock=clock,
            run_timeout_seconds=1.0,
        )
        self.assertEqual(len(actual_calls), 17)
        self.assertEqual(result.row.sat_calls, 17)
        self.assertEqual(result.row.deduction_steps, 0)
        self.assertEqual(len(result.trace.final_queries), 17)
        self.assertTrue(all(q.caller.value == "AGENT" for q in result.trace.final_queries))
        self.assertTrue(all(q.outcome.value in ("SAT", "UNSAT")
                            for q in result.trace.final_queries))

    def test_uniqueness_load_error_replaces_stale_output_with_blank_measurements(self):
        with TemporaryDirectory() as tmp:
            out = Path(tmp)
            uniqueness = out / "uniqueness.csv"
            uniqueness.write_text("STALE", encoding="utf-8")
            _, metadata = run_experiment_suite(
                [out / "missing.json"], out_dir=out, uniqueness_csv_path=uniqueness,
            )
            self.assertEqual(len(metadata.errors), 1)
            with uniqueness.open(encoding="utf-8", newline="") as f:
                row, = list(csv.DictReader(f))
            self.assertEqual(row["status"], "ERROR")
            self.assertEqual(row["size"], "")
            self.assertEqual(row["sat_calls"], "")

    def test_cli_reports_uniqueness_timeout_with_measured_stats(self):
        timed_out = UniquenessRow("demo_3x3_chain", 3, "TIMEOUT", 9, 0, 17,
                                 2, 3, 4, 1, 0.2)
        with TemporaryDirectory() as tmp, redirect_stdout(io.StringIO()), \
                redirect_stderr(io.StringIO()) as stderr:
            out = Path(tmp)
            with patch("experiments.runner.measure_uniqueness", return_value=timed_out):
                code = runner_main(["--puzzles", str(DEMO_PATH), "--out-dir", str(out),
                                    "--uniqueness-out", str(out / "uniqueness.csv")])
            self.assertEqual(code, 1)
            self.assertIn("Offline uniqueness", stderr.getvalue())
            with (out / "uniqueness.csv").open(encoding="utf-8", newline="") as f:
                row, = list(csv.DictReader(f))
            self.assertEqual(row["status"], "TIMEOUT")
            self.assertEqual(row["sat_calls"], "2")
            self.assertEqual(row["decisions"], "3")

    def test_clean_source_guard_and_recorded_revision(self):
        for dirty in (True, None):
            with self.subTest(dirty=dirty), TemporaryDirectory() as tmp:
                out = Path(tmp) / "not-created"
                with patch("experiments.runner._detect_git_commit", return_value="abc123"), \
                        patch("experiments.runner._detect_git_dirty", return_value=dirty), \
                        patch("experiments.runner.run_puzzle_path") as run:
                    with self.assertRaisesRegex(ValueError, "clean Git"):
                        run_experiment_suite([DEMO_PATH], out_dir=out, require_clean_source=True)
                self.assertFalse(out.exists())
                run.assert_not_called()
        with TemporaryDirectory() as tmp:
            with patch("experiments.runner._detect_git_commit", return_value="abc123"), \
                    patch("experiments.runner._detect_git_dirty", return_value=False):
                _, metadata = run_experiment_suite(
                    [DEMO_PATH], out_dir=tmp, require_clean_source=True,
                )
            self.assertEqual(metadata.git_commit, "abc123")
            self.assertIs(metadata.git_dirty, False)
            self.assertIs(json.loads((Path(tmp) / "run_metadata.json").read_text(
                encoding="utf-8"))["git_dirty"], False)

    def test_unexpected_error_leaves_unverified_totals_empty_not_zero(self):
        puzzle = load_puzzle(DEMO_PATH)
        calls = 0

        def crashing_solver(
            cnf: CNF,
            assumptions: tuple[Literal, ...] = (),
            *,
            timeout_seconds: float | None = None,
        ) -> SatResult:
            nonlocal calls
            calls += 1
            if calls == 2:
                raise RuntimeError("Injected solver failure")
            return solve(cnf, assumptions, timeout_seconds=timeout_seconds)

        result = run_single_puzzle(
            puzzle,
            configuration="error-test",
            sat_solver=crashing_solver,
        )
        row = result.row
        csv_dict = row.to_csv_dict()

        self.assertEqual(row.outcome, "ERROR")
        self.assertIsNotNone(result.error)
        self.assertEqual(result.error.error_type, "RuntimeError")
        self.assertEqual(csv_dict["primary_variables"], 9)
        self.assertEqual(csv_dict["initial_clauses"], 3)
        self.assertEqual(csv_dict["deduction_steps"], 0)
        # Unfinished/untrusted aggregates must be empty strings, not 0
        self.assertEqual(csv_dict["peak_auxiliary_variables"], "")
        self.assertEqual(csv_dict["peak_clauses"], "")
        self.assertEqual(csv_dict["sat_calls"], "")
        self.assertEqual(csv_dict["decisions"], "")
        self.assertEqual(csv_dict["propagations"], "")
        self.assertEqual(csv_dict["backtracks"], "")

    def test_load_failure_creates_error_row_with_empty_unmeasured_fields(self):
        with TemporaryDirectory() as tmp:
            bad_path = Path(tmp) / "broken_puzzle.json"
            bad_path.write_text("{not valid json", encoding="utf-8")

            result = run_puzzle_path(bad_path, configuration="load-error")
            csv_dict = result.row.to_csv_dict()

            self.assertIsNone(result.trace)
            self.assertIsNotNone(result.error)
            self.assertEqual(csv_dict["puzzle_id"], "broken_puzzle")
            self.assertEqual(csv_dict["configuration"], "load-error")
            self.assertEqual(csv_dict["outcome"], "ERROR")
            for key in (
                "size",
                "primary_variables",
                "peak_auxiliary_variables",
                "initial_clauses",
                "peak_clauses",
                "sat_calls",
                "decisions",
                "propagations",
                "backtracks",
                "deduction_steps",
                "runtime_seconds",
            ):
                self.assertEqual(csv_dict[key], "", f"Expected empty string for {key}")

    def test_stuck_puzzle_preserves_valid_gameplay_measurements(self):
        puzzle = load_puzzle(DEMO_PATH)
        first = replace(
            puzzle.cards[0],
            hidden_clue=Clue(
                "only_known_fact",
                ClueType.FACT,
                people=("A1",),
                status=Verdict.INNOCENT,
            ),
        )
        stuck_puzzle = replace(puzzle, id="stuck_3x3", cards=(first,) + puzzle.cards[1:])
        result = run_single_puzzle(stuck_puzzle, configuration="stuck-check")
        row = result.row

        self.assertEqual(row.outcome, "STUCK")
        self.assertEqual(row.deduction_steps, 0)
        self.assertEqual(row.sat_calls, 17)
        self.assertEqual(row.initial_clauses, 2)
        self.assertEqual(row.peak_clauses, 2)

    def test_measure_uniqueness_and_timeout_accounting(self):
        puzzle = load_puzzle(DEMO_PATH)
        u_row = measure_uniqueness(puzzle)
        self.assertEqual(u_row.puzzle_id, "demo_3x3_chain")
        self.assertEqual(u_row.status, "UNIQUE")
        self.assertEqual(u_row.primary_variables, 9)
        self.assertEqual(u_row.auxiliary_variables, 0)
        self.assertEqual(u_row.full_clue_clauses, 17)
        self.assertEqual(u_row.sat_calls, 2)

        # Simulate timeout on the second SAT call of uniqueness check
        first_res = SatResult(
            True,
            {v: False for v in range(1, 10)},
            SolverStats(decisions=3, propagations=10, backtracks=1, runtime_seconds=0.02),
        )
        timeout_err = UniquenessTimeoutError(
            SolverStats(decisions=4, propagations=6, backtracks=2, runtime_seconds=0.05),
            completed_results=(first_res,),
        )
        with patch(
            "experiments.runner.check_uniqueness_detailed",
            side_effect=timeout_err,
        ):
            timed_out_row = measure_uniqueness(puzzle, sat_timeout_seconds=0.05)

        self.assertEqual(timed_out_row.status, "TIMEOUT")
        self.assertEqual(timed_out_row.sat_calls, 2)
        self.assertEqual(timed_out_row.decisions, 3 + 4)
        self.assertEqual(timed_out_row.propagations, 10 + 6)
        self.assertEqual(timed_out_row.backtracks, 1 + 2)
        self.assertAlmostEqual(timed_out_row.solver_runtime_seconds, 0.07)

    def test_suite_writes_valid_csv_and_metadata_v1(self):
        with TemporaryDirectory() as tmp:
            out_dir = Path(tmp) / "results"
            trace_dir = Path(tmp) / "traces"
            uniqueness_csv = out_dir / "uniqueness.csv"
            puzzles = sorted(PUZZLES_DIR.glob("*.json"))
            expected_count = len(puzzles)
            self.assertGreaterEqual(expected_count, 7)

            results, metadata = run_experiment_suite(
                puzzles,
                out_dir=out_dir,
                configuration="standard",
                run_id="test-suite-v1",
                sat_timeout_seconds=5.0,
                trace_dir=trace_dir,
                uniqueness_csv_path=uniqueness_csv,
            )

            self.assertEqual(len(results), expected_count)
            self.assertEqual(metadata.schema_version, 1)
            self.assertEqual(metadata.run_id, "test-suite-v1")
            self.assertEqual(metadata.configuration, "standard")
            self.assertEqual(metadata.sat_timeout_seconds, 5.0)
            self.assertIsNone(metadata.run_timeout_seconds)
            self.assertEqual(len(metadata.errors), 0)
            # Verify ISO 8601 timestamp with timezone
            parsed_dt = datetime.fromisoformat(metadata.created_at)
            self.assertIsNotNone(parsed_dt.tzinfo)

            csv_path = out_dir / "results.csv"
            meta_path = out_dir / "run_metadata.json"
            self.assertTrue(csv_path.is_file())
            self.assertTrue(meta_path.is_file())
            self.assertTrue(uniqueness_csv.is_file())

            with csv_path.open("r", encoding="utf-8", newline="") as handle:
                reader = csv.DictReader(handle)
                self.assertEqual(tuple(reader.fieldnames or ()), CSV_FIELDNAMES)
                rows = list(reader)
            self.assertEqual(len(rows), expected_count)
            self.assertTrue(all(r["outcome"] == "SOLVED" for r in rows))

            with uniqueness_csv.open("r", encoding="utf-8", newline="") as handle:
                u_reader = csv.DictReader(handle)
                self.assertEqual(
                    tuple(u_reader.fieldnames or ()), UNIQUENESS_CSV_FIELDNAMES
                )
                u_rows = list(u_reader)
            self.assertEqual(len(u_rows), expected_count)
            self.assertTrue(all(r["status"] == "UNIQUE" for r in u_rows))

            meta_json = json.loads(meta_path.read_text(encoding="utf-8"))
            self.assertEqual(meta_json["schema_version"], 1)
            self.assertEqual(meta_json["run_id"], "test-suite-v1")
            self.assertEqual(len(meta_json["puzzle_ids"]), expected_count)
            self.assertIn("puzzle_5x5_chain", meta_json["puzzle_ids"])

    def test_real_dpll_timeout_with_patched_clock(self):
        puzzle = load_puzzle(DEMO_PATH)
        with patch("griductive.sat.dpll.perf_counter", FakeClock(step=1.0)):
            result = run_single_puzzle(
                puzzle,
                configuration="dpll-timeout",
                sat_timeout_seconds=0.5,
            )
        self.assertEqual(result.row.outcome, "TIMEOUT")
        self.assertEqual(result.row.sat_calls, 1)
        self.assertEqual(result.row.deduction_steps, 0)
        self.assertEqual(result.row.initial_clauses, 3)

    def test_invalid_encoder_leaves_initial_clauses_empty(self):
        puzzle = load_puzzle(DEMO_PATH)
        result = run_single_puzzle(
            puzzle,
            configuration="bad-encoder",
            encoder=lambda _state: CNF(clauses=((1,),), primary_count=4, auxiliary_count=0),
        )
        csv_dict = result.row.to_csv_dict()
        self.assertEqual(result.row.outcome, "ERROR")
        self.assertEqual(csv_dict["initial_clauses"], "")
        self.assertEqual(csv_dict["peak_clauses"], "")
        self.assertEqual(csv_dict["sat_calls"], "")

    def test_cli_main_runs_and_returns_zero_on_solved(self):
        with TemporaryDirectory() as tmp:
            out_dir = Path(tmp) / "cli_out"
            buf = io.StringIO()
            with redirect_stdout(buf):
                exit_code = runner_main(
                    [
                        "--puzzles",
                        str(DEMO_PATH),
                        "--out-dir",
                        str(out_dir),
                        "--configuration",
                        "cli-test",
                        "--run-id",
                        "cli-run-1",
                        "--sat-timeout",
                        "5",
                    ]
                )
            self.assertEqual(exit_code, 0)
            self.assertIn("demo_3x3_chain (cli-test): SOLVED", buf.getvalue())
            self.assertTrue((out_dir / "results.csv").is_file())
            self.assertTrue((out_dir / "run_metadata.json").is_file())

    def test_cli_invalid_arguments_exit_with_code_two(self):
        for bad_args in (
            ["--sat-timeout", "0"],
            ["--sat-timeout", "-1"],
            ["--run-timeout", "nan"],
            ["--configuration", "   "],
            ["--run-id", ""],
        ):
            with self.subTest(args=bad_args):
                with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as caught:
                    runner_main(bad_args)
                self.assertEqual(caught.exception.code, 2)


if __name__ == "__main__":
    unittest.main()
