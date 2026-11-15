"""CLI acceptance; fault injection is limited to errors/clock, not normal solving."""

from contextlib import redirect_stdout, redirect_stderr
from dataclasses import replace
import io
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import main as terminal
from griductive.core.models import Clue, ClueType, Verdict
from griductive.game.loader import load_puzzle

ROOT = Path(__file__).resolve().parents[1]
ENTRY = ROOT / "Source/main.py"
DEMO = ROOT / "data/puzzles/demo_3x3_chain.json"


class CliTests(unittest.TestCase):
    def run_cli(self, *args, cwd=ROOT, bootstrap=None):
        env = os.environ.copy()
        env["PYTHONPATH"] = str(ROOT / "Source")
        env["PYTHONIOENCODING"] = "utf-8"
        command = [sys.executable, str(ENTRY)] if bootstrap is None else [
            sys.executable, "-c", bootstrap]
        return subprocess.run(command + [str(a) for a in args], cwd=cwd, env=env,
                              capture_output=True, text=True, encoding="utf-8", timeout=30)

    def test_help_and_import_check_do_not_solve(self):
        for args in (("--help",), ("--check",)):
            result = self.run_cli(*args)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertNotIn("STEP ", result.stdout)
        with patch.object(terminal, "load_puzzle") as loader, redirect_stdout(io.StringIO()):
            self.assertEqual(terminal.main(["--check"]), 0)
        loader.assert_not_called()

    def test_run_from_repo_source_and_external_directory(self):
        cases = [(ROOT, "Source/main.py", "data/puzzles/demo_3x3_chain.json"),
                 (ROOT / "Source", "main.py", "../data/puzzles/demo_3x3_chain.json")]
        with TemporaryDirectory() as tmp:
            cases.append((Path(tmp), str(ENTRY), str(DEMO)))
            for cwd, entry, puzzle in cases:
                with self.subTest(cwd=cwd):
                    result = subprocess.run(
                        [sys.executable, entry, "--puzzle", puzzle], cwd=cwd,
                        capture_output=True, text=True, timeout=30)
                    self.assertEqual(result.returncode, 0, result.stderr)
                    self.assertEqual(result.stdout.count("STEP "), 8)
                    self.assertIn("OUTCOME SOLVED: 8 reveals", result.stdout)
                    self.assertNotIn("hidden_status", result.stdout)
                    self.assertNotIn("assignment", result.stdout)

    def test_puzzle_mode_does_not_launch_gui_or_construct_tk(self):
        with TemporaryDirectory() as tmp:
            out = Path(tmp) / "headless.json"
            with patch("griductive.gui.app.launch", side_effect=AssertionError("CLI launched GUI")), \
                    patch("tkinter.Tk", side_effect=AssertionError("CLI constructed Tk")), \
                    redirect_stdout(io.StringIO()):
                code = terminal.main(["--puzzle", str(DEMO), "--trace", str(out)])
            self.assertEqual(code, 0)
            self.assertEqual(json.loads(out.read_text(encoding="utf-8"))["outcome"], "SOLVED")

    def test_trace_directory_created_and_json_matches_moves(self):
        with TemporaryDirectory() as tmp:
            out = Path(tmp) / "new/trace.json"
            result = self.run_cli("--puzzle", DEMO, "--trace", out, "--sat-timeout", "5")
            self.assertEqual(result.returncode, 0, result.stderr)
            trace = json.loads(out.read_text(encoding="utf-8"))
            self.assertEqual(trace["outcome"], "SOLVED")
            self.assertEqual(trace["schema_version"], 1)
            self.assertEqual([s["cell"] for s in trace["steps"]],
                             ["B1", "C1", "A2", "B2", "C2", "A3", "B3", "C3"])
            self.assertEqual(len(trace["initial_state"]["revealed_clues"]), 1)
            self.assertEqual(len(trace["final_queries"]), 1)

    def test_invalid_argument_combinations_and_timeouts(self):
        cases = [
            ["--check", "--puzzle", str(DEMO)],
            ["--check", "--trace", "unused.json"],
            ["--trace", "unused.json"],
            ["--sat-timeout", "5"],
            ["--puzzle"],
            ["--unknown"],
        ]
        cases += [["--puzzle", str(DEMO), "--sat-timeout", bad]
                  for bad in ("0", "-1", "nan", "inf", "-inf", "abc")]
        for args in cases:
            with self.subTest(args=args):
                result = self.run_cli(*args)
                self.assertEqual(result.returncode, 2, result.stderr)
                self.assertNotIn("STEP ", result.stdout)

    def test_trace_cannot_overwrite_normalized_input_path(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "puzzle.json"
            path.write_bytes(DEMO.read_bytes())
            before = path.read_bytes()
            result = self.run_cli("--puzzle", path, "--trace", path.parent / "." / path.name)
            self.assertEqual(result.returncode, 2)
            self.assertEqual(path.read_bytes(), before)
            alias = path.parent / "hardlink.json"
            os.link(path, alias)
            result = self.run_cli("--puzzle", path, "--trace", alias)
            self.assertEqual(result.returncode, 2)
            self.assertEqual(path.read_bytes(), before)

    def test_load_failures_do_not_create_trace(self):
        with TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            bad = tmp / "invalid.json"
            bad.write_text("{broken", encoding="utf-8")
            invalid_data = tmp / "invalid-data.json"
            invalid_data.write_text("{}", encoding="utf-8")
            out = tmp / "not-created/trace.json"
            for path in (tmp / "missing.json", bad, invalid_data):
                result = self.run_cli("--puzzle", path, "--trace", out)
                self.assertEqual(result.returncode, 1)
                self.assertIn("ERROR loading puzzle", result.stderr)
                self.assertFalse(out.exists())
                self.assertFalse(out.parent.exists())

    def test_path_validation_errors_do_not_start_game_or_write_trace(self):
        with TemporaryDirectory() as tmp:
            out = Path(tmp) / "keep.json"
            out.write_text("keep", encoding="utf-8")
            for operation, error in (
                ("resolve", OSError("cannot resolve path")),
                ("resolve", RuntimeError("symlink loop")),
                ("samefile", PermissionError("cannot compare files")),
            ):
                with self.subTest(operation=operation, error=type(error).__name__):
                    with patch.object(terminal.Path, operation, side_effect=error), \
                            patch.object(terminal, "load_puzzle") as loader, \
                            redirect_stdout(io.StringIO()) as stdout, \
                            redirect_stderr(io.StringIO()) as stderr:
                        code = terminal.main(["--puzzle", str(DEMO), "--trace", str(out)])
                    self.assertEqual(code, 1)
                    self.assertIn("ERROR checking paths", stderr.getvalue())
                    self.assertNotIn("STEP ", stdout.getvalue())
                    loader.assert_not_called()
                    self.assertEqual(out.read_text(encoding="utf-8"), "keep")

    def test_export_failure_is_reported_separately(self):
        with TemporaryDirectory() as tmp:
            parent_file = Path(tmp) / "a-file"
            parent_file.write_text("keep", encoding="utf-8")
            result = self.run_cli("--puzzle", DEMO, "--trace", parent_file / "trace.json")
            self.assertEqual(result.returncode, 1)
            self.assertIn("ERROR exporting trace", result.stderr)
            self.assertEqual(parent_file.read_text(encoding="utf-8"), "keep")

    def test_real_timeout_subprocess_exports_partial_trace(self):
        # Actual DPLL with deterministic elapsed time, no oracle or scripted decision.
        bootstrap = (
            "import itertools\nfrom unittest.mock import patch\nimport main\n"
            "clock = itertools.count()\n"
            "with patch('griductive.sat.dpll.perf_counter', side_effect=lambda: next(clock)):\n"
            "    raise SystemExit(main.main())\n"
        )
        with TemporaryDirectory() as tmp:
            out = Path(tmp) / "timeout.json"
            result = self.run_cli("--puzzle", DEMO, "--sat-timeout", "0.5",
                                  "--trace", out, bootstrap=bootstrap)
            self.assertEqual(result.returncode, 1, result.stderr)
            self.assertIn("OUTCOME TIMEOUT: 0 reveals", result.stdout)
            trace = json.loads(out.read_text(encoding="utf-8"))
            self.assertEqual(trace["outcome"], "TIMEOUT")
            self.assertEqual(trace["steps"], [])
            self.assertEqual(len(trace["final_queries"]), 1)
            self.assertEqual(trace["final_queries"][0]["outcome"], "TIMEOUT")
            self.assertEqual(trace["final_queries"][0]["caller"], "AGENT")

    def test_valid_but_uninformative_puzzle_stops_without_guessing(self):
        with TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            data = json.loads(DEMO.read_text(encoding="utf-8"))
            data["cards"][0]["hidden_clue"] = {
                "id": "only_known", "kind": "FACT", "people": ["A1"], "status": "INNOCENT"}
            puzzle = tmp / "stuck.json"
            puzzle.write_text(json.dumps(data), encoding="utf-8")
            out = tmp / "stuck-trace.json"
            result = self.run_cli("--puzzle", puzzle, "--trace", out)
            self.assertEqual(result.returncode, 1, result.stderr)
            self.assertIn("OUTCOME STUCK: 0 reveals", result.stdout)
            self.assertEqual(json.loads(out.read_text(encoding="utf-8"))["outcome"], "STUCK")

    def test_inconsistent_status_at_logic_boundary(self):
        # Loader deliberately bypassed only to exercise the CLI terminal status.
        # A production loader must continue rejecting this false clue.
        puzzle = load_puzzle(DEMO)
        first = replace(puzzle.cards[0], hidden_clue=Clue(
            "false_fact", ClueType.FACT, people=("A1",), status=Verdict.CRIMINAL))
        puzzle = replace(puzzle, cards=(first,) + puzzle.cards[1:])
        with TemporaryDirectory() as tmp:
            out = Path(tmp) / "inconsistent.json"
            with patch.object(terminal, "load_puzzle", return_value=puzzle), \
                    redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
                code = terminal.main(["--puzzle", str(DEMO), "--trace", str(out)])
            self.assertEqual(code, 1)
            self.assertEqual(json.loads(out.read_text(encoding="utf-8"))["outcome"], "INCONSISTENT")

    def test_unexpected_run_error_still_exports_error_trace(self):
        real_iter_solve = terminal.GameController.iter_solve

        def fail_after_accepted_step(controller):
            yield next(real_iter_solve(controller))
            raise RuntimeError("injected run failure")

        with TemporaryDirectory() as tmp:
            out = Path(tmp) / "error.json"
            with patch.object(terminal.GameController, "iter_solve",
                              fail_after_accepted_step), \
                    redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()) as stderr:
                code = terminal.main(["--puzzle", str(DEMO), "--trace", str(out)])
            self.assertEqual(code, 1)
            self.assertIn("ERROR solving puzzle", stderr.getvalue())
            data = json.loads(out.read_text(encoding="utf-8"))
            self.assertEqual(data["outcome"], "ERROR")
            self.assertEqual(len(data["steps"]), 1)
            self.assertEqual(data["steps"][0]["cell"], "B1")
            self.assertEqual(len(data["steps"][0]["queries"]), 34)


if __name__ == "__main__":
    unittest.main()
