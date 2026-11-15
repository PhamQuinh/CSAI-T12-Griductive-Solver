"""GUI and terminal entry point using the same Engine and controller."""

import argparse
from dataclasses import asdict
from importlib import import_module
import json
from math import isfinite
from pathlib import Path
import sys

from griductive.agent.solver import LogicAgent, MoveStatus
from griductive.agent.trace import RunOutcome
from griductive.application.controller import GameController
from griductive.core.errors import SolverTimeoutError
from griductive.game.engine import GameEngine
from griductive.game.loader import load_puzzle


MODULES = (
    "core.models", "core.errors", "core.variables", "core.regions",
    "game.models", "game.loader", "game.engine",
    "logic.cnf", "logic.encoder", "logic.semantics", "logic.uniqueness",
    "sat.dpll", "agent.solver", "agent.trace", "application.controller", "gui.app",
)


def _positive_seconds(value: str) -> float:
    try:
        seconds = float(value)
    except ValueError as error:
        raise argparse.ArgumentTypeError("must be a finite positive number") from error
    if not isfinite(seconds) or seconds <= 0:
        raise argparse.ArgumentTypeError("must be a finite positive number")
    return seconds


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Griductive Solver: launch GUI by default; use --puzzle for CLI solving."
    )
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--check", action="store_true", help="Check module imports only")
    mode.add_argument("--puzzle", type=Path, help="Puzzle JSON path, relative to current directory")
    parser.add_argument("--trace", type=Path, help="Write public trace v1 as UTF-8 JSON")
    parser.add_argument("--sat-timeout", type=_positive_seconds, metavar="SECONDS",
                        help="Time limit for EACH SAT call (default: unlimited)")
    args = parser.parse_args(argv)
    if args.puzzle is None and (args.trace is not None or args.sat_timeout is not None):
        parser.error("--trace and --sat-timeout require --puzzle")
    if args.puzzle is not None and args.trace is not None:
        try:
            same_path = args.puzzle.resolve() == args.trace.resolve()
            same_file = (args.puzzle.exists() and args.trace.exists()
                         and args.puzzle.samefile(args.trace))
        except (OSError, RuntimeError) as error:
            print(f"ERROR checking paths: {type(error).__name__}: {error}", file=sys.stderr)
            return 1
        if same_path or same_file:
            parser.error("--trace must not overwrite the puzzle file")
    if args.check:
        for name in MODULES:
            import_module(f"griductive.{name}")
        print(f"OK: {len(MODULES)} modules imported. Import check only; no solver/game execution.")
        return 0
    if args.puzzle is None:
        from griductive.gui.app import launch

        launch()
        return 0

    try:
        puzzle = load_puzzle(args.puzzle)
        agent = LogicAgent(sat_timeout_seconds=args.sat_timeout)
        engine = GameEngine(puzzle, classify_public=agent.classify)
        controller = GameController(engine, agent, puzzle_id=puzzle.id)
    except Exception as error:
        print(f"ERROR loading puzzle: {type(error).__name__}: {error}", file=sys.stderr)
        return 1

    try:
        for decision in controller.iter_solve():
            if decision.status is MoveStatus.FORCED:
                step = controller.trace.steps[-1]
                clue = json.dumps(asdict(step.revealed_clue), ensure_ascii=True)
                print(f"STEP {step.step}: {step.cell} {step.verdict.value} | {clue}")
    except SolverTimeoutError:
        # Controller already retained the real query trail and partial stats.
        print("TIMEOUT: SAT call exceeded its time limit", file=sys.stderr)
    except Exception as error:
        controller.trace.outcome = RunOutcome.ERROR
        print(f"ERROR solving puzzle: {type(error).__name__}: {error}", file=sys.stderr)

    if args.trace is not None:
        try:
            args.trace.parent.mkdir(parents=True, exist_ok=True)
            controller.export_trace(args.trace)
        except Exception as error:
            print(f"ERROR exporting trace: {type(error).__name__}: {error}", file=sys.stderr)
            return 1
    print(f"OUTCOME {controller.trace.outcome.value}: {len(controller.trace.steps)} reveals")
    return 0 if controller.trace.outcome is RunOutcome.SOLVED else 1


if __name__ == "__main__":
    raise SystemExit(main())
