"""Batch experiment runner and offline uniqueness profiler (Task D).

Follows the version 1 measurement and export contracts in experiments/README.md
and docs/task-a-handoff.md:
  - Uses the shared GameController(engine, agent, puzzle_id=...).iter_solve()
    loop rather than a separate solver loop.
  - Counts every AGENT and ENGINE SatQuery recorded in trace.steps and
    trace.final_queries exactly once; never adds SolverTimeoutError.stats a
    second time because LogicAgent already places partial stats in the final
    TIMEOUT query.
  - Tracks CNF clause and auxiliary-variable counts across KBs actually built
    during gameplay (excluding temporary assumption unit clauses).
  - Enforces optional run_timeout_seconds by passing remaining run time into
    each SAT call and raising SolverTimeoutError when the run budget expires.
  - Preserves TIMEOUT and ERROR rows in results.csv; unmeasured fields remain
    empty strings ("") rather than fabricated zeros.
  - Evaluates full-clue uniqueness offline in a separate pass without hidden
    status labels, properly accounting for UniquenessTimeoutError.
"""

from __future__ import annotations

import argparse
from collections.abc import Callable, Sequence
import csv
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
import json
from math import isfinite
from pathlib import Path
import platform
import subprocess
import sys
from time import perf_counter

ROOT = Path(__file__).resolve().parents[1]
SOURCE_DIR = ROOT / "Source"
if str(SOURCE_DIR) not in sys.path:
    sys.path.insert(0, str(SOURCE_DIR))

from griductive.agent.solver import LogicAgent, SatSolver, StateEncoder
from griductive.agent.trace import DeductionTrace, RunOutcome, SatQuery, write_trace
from griductive.application.controller import GameController
from griductive.core.errors import SolverTimeoutError
from griductive.core.models import PublicState
from griductive.game.engine import GameEngine
from griductive.game.loader import load_puzzle
from griductive.game.models import Puzzle
from griductive.logic.cnf import CNF, Literal
from griductive.logic.encoder import encode_clues, encode_public_state
from griductive.logic.uniqueness import (
    UniquenessTimeoutError,
    check_uniqueness_detailed,
)
import griductive.sat.dpll as _dpll
from griductive.sat.dpll import SatResult, SolverStats, solve

_ORIG_PERF_COUNTER = perf_counter


def _default_clock() -> float:
    if perf_counter is not _ORIG_PERF_COUNTER:
        return perf_counter()
    return _dpll.perf_counter()

DEFAULT_PUZZLES_DIR = ROOT / "data" / "puzzles"
DEFAULT_OUTPUT_DIR = ROOT / "outputs" / "experiments"

CSV_FIELDNAMES: tuple[str, ...] = (
    "puzzle_id",
    "size",
    "configuration",
    "outcome",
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
)

UNIQUENESS_CSV_FIELDNAMES: tuple[str, ...] = (
    "puzzle_id",
    "size",
    "status",
    "primary_variables",
    "auxiliary_variables",
    "full_clue_clauses",
    "sat_calls",
    "decisions",
    "propagations",
    "backtracks",
    "solver_runtime_seconds",
)


def _validate_optional_timeout(value: float | None, name: str) -> None:
    if value is not None and (
        isinstance(value, bool)
        or not isinstance(value, (int, float))
        or not isfinite(value)
        or value <= 0
    ):
        raise ValueError(f"{name} must be a finite positive number or None")


def _validate_configuration(configuration: str) -> None:
    if not isinstance(configuration, str) or not configuration.strip():
        raise ValueError("configuration must be a nonempty string")


@dataclass(frozen=True)
class ExperimentRow:
    """Single row of results.csv (schema v1). None serializes as empty string."""

    puzzle_id: str
    size: int | None
    configuration: str
    outcome: str
    primary_variables: int | None
    peak_auxiliary_variables: int | None
    initial_clauses: int | None
    peak_clauses: int | None
    sat_calls: int | None
    decisions: int | None
    propagations: int | None
    backtracks: int | None
    deduction_steps: int | None
    runtime_seconds: float | None

    def to_csv_dict(self) -> dict[str, str | int]:
        return {
            "puzzle_id": self.puzzle_id,
            "size": "" if self.size is None else self.size,
            "configuration": self.configuration,
            "outcome": self.outcome,
            "primary_variables": "" if self.primary_variables is None else self.primary_variables,
            "peak_auxiliary_variables": (
                "" if self.peak_auxiliary_variables is None else self.peak_auxiliary_variables
            ),
            "initial_clauses": "" if self.initial_clauses is None else self.initial_clauses,
            "peak_clauses": "" if self.peak_clauses is None else self.peak_clauses,
            "sat_calls": "" if self.sat_calls is None else self.sat_calls,
            "decisions": "" if self.decisions is None else self.decisions,
            "propagations": "" if self.propagations is None else self.propagations,
            "backtracks": "" if self.backtracks is None else self.backtracks,
            "deduction_steps": "" if self.deduction_steps is None else self.deduction_steps,
            "runtime_seconds": (
                "" if self.runtime_seconds is None else f"{self.runtime_seconds:.6f}"
            ),
        }


@dataclass(frozen=True)
class ExperimentErrorRecord:
    """Recorded in run_metadata.json when a puzzle run times out or fails."""

    puzzle_id: str
    configuration: str
    outcome: str
    error_type: str
    message: str


@dataclass(frozen=True)
class RunMetadata:
    """Version 1 experiment metadata stored alongside results.csv."""

    run_id: str
    created_at: str
    git_commit: str | None
    python_version: str
    platform: str
    configuration: str
    puzzle_ids: tuple[str, ...]
    sat_timeout_seconds: float | None
    run_timeout_seconds: float | None
    errors: tuple[ExperimentErrorRecord, ...] = ()
    schema_version: int = 1
    git_dirty: bool | None = None

    def to_dict(self) -> dict[str, object]:
        return {
            "schema_version": self.schema_version,
            "run_id": self.run_id,
            "created_at": self.created_at,
            "git_commit": self.git_commit,
            "git_dirty": self.git_dirty,
            "python_version": self.python_version,
            "platform": self.platform,
            "configuration": self.configuration,
            "puzzle_ids": list(self.puzzle_ids),
            "sat_timeout_seconds": self.sat_timeout_seconds,
            "run_timeout_seconds": self.run_timeout_seconds,
            "errors": [asdict(err) for err in self.errors],
        }


@dataclass(frozen=True)
class SingleRunResult:
    """Complete result of running one puzzle through GameController."""

    row: ExperimentRow
    trace: DeductionTrace | None
    error: ExperimentErrorRecord | None = None
    puzzle: Puzzle | None = None


@dataclass(frozen=True)
class UniquenessRow:
    """Offline full-clue uniqueness measurement (separate from gameplay trace)."""

    puzzle_id: str
    size: int | None
    status: str
    primary_variables: int | None
    auxiliary_variables: int | None
    full_clue_clauses: int | None
    sat_calls: int | None
    decisions: int | None
    propagations: int | None
    backtracks: int | None
    solver_runtime_seconds: float | None

    def to_csv_dict(self) -> dict[str, str | int]:
        return {
            name: ("" if value is None else
                   f"{value:.6f}" if name == "solver_runtime_seconds" else value)
            for name, value in asdict(self).items()
        }


def _failed_uniqueness_row(puzzle_id: str, size: int | None) -> UniquenessRow:
    return UniquenessRow(
        puzzle_id=puzzle_id, size=size, status=RunOutcome.ERROR.value,
        primary_variables=None if size is None else size * size,
        auxiliary_variables=None, full_clue_clauses=None, sat_calls=None,
        decisions=None, propagations=None, backtracks=None,
        solver_runtime_seconds=None,
    )


class _CnfTracker:
    """Track clause and auxiliary-variable counts across KBs actually built."""

    def __init__(self, base_encoder: StateEncoder = encode_public_state) -> None:
        self._base_encoder = base_encoder
        self.initial_clauses: int | None = None
        self.peak_clauses: int | None = None
        self.peak_auxiliary_variables: int | None = None

    def __call__(self, state: PublicState) -> CNF:
        cnf = self._base_encoder(state)
        if (
            isinstance(cnf, CNF)
            and type(cnf.primary_count) is int
            and cnf.primary_count == state.size * state.size
            and type(cnf.auxiliary_count) is int
            and cnf.auxiliary_count >= 0
            and isinstance(cnf.clauses, tuple)
        ):
            clause_count = len(cnf.clauses)
            aux_count = cnf.auxiliary_count
            if self.initial_clauses is None:
                self.initial_clauses = clause_count
                self.peak_clauses = clause_count
                self.peak_auxiliary_variables = aux_count
            else:
                assert self.peak_clauses is not None
                assert self.peak_auxiliary_variables is not None
                self.peak_clauses = max(self.peak_clauses, clause_count)
                self.peak_auxiliary_variables = max(self.peak_auxiliary_variables, aux_count)
        return cnf


def _all_trace_queries(trace: DeductionTrace) -> tuple[SatQuery, ...]:
    """Return every AGENT and ENGINE query in trace.steps and trace.final_queries once."""
    step_queries = [query for step in trace.steps for query in step.queries]
    return (*step_queries, *trace.final_queries)


def run_single_puzzle(
    puzzle: Puzzle,
    *,
    configuration: str = "default",
    sat_timeout_seconds: float | None = None,
    run_timeout_seconds: float | None = None,
    encoder: StateEncoder = encode_public_state,
    sat_solver: SatSolver = solve,
    clock: Callable[[], float] | None = None,
) -> SingleRunResult:
    """Run one loaded Puzzle through GameController.iter_solve and collect metrics."""
    if not isinstance(puzzle, Puzzle):
        raise TypeError(f"Expected Puzzle instance, got {type(puzzle).__name__}")
    _validate_configuration(configuration)
    _validate_optional_timeout(sat_timeout_seconds, "sat_timeout_seconds")
    _validate_optional_timeout(run_timeout_seconds, "run_timeout_seconds")

    active_clock = _default_clock if clock is None else clock
    tracker = _CnfTracker(encoder)
    run_deadline: float | None = None
    budget_expired_before_sat = False

    def timed_solver(
        cnf: CNF,
        assumptions: tuple[Literal, ...] = (),
        *,
        timeout_seconds: float | None = None,
    ) -> SatResult:
        nonlocal budget_expired_before_sat
        effective = timeout_seconds
        if run_deadline is not None:
            remaining = run_deadline - active_clock()
            if remaining <= 0:
                budget_expired_before_sat = True
                # Transport the cancellation through Agent/controller's timeout
                # path. This is NOT a DPLL invocation; remove its temporary
                # TIMEOUT record below before exposing trace or measurements.
                raise SolverTimeoutError(SolverStats(0, 0, 0, 0.0))
            effective = remaining if effective is None else min(effective, remaining)
        return sat_solver(cnf, assumptions, timeout_seconds=effective)

    agent = LogicAgent(
        encoder=tracker,
        sat_solver=timed_solver,
        sat_timeout_seconds=sat_timeout_seconds,
    )
    engine = GameEngine(puzzle, classify_public=agent.classify)
    controller = GameController(engine, agent, puzzle_id=puzzle.id)

    error_record: ExperimentErrorRecord | None = None
    start = active_clock()
    if run_timeout_seconds is not None:
        run_deadline = start + run_timeout_seconds

    try:
        for _ in controller.iter_solve():
            pass
    except SolverTimeoutError as err:
        if budget_expired_before_sat:
            # Controller validated and retained the operation's query context.
            # Only its last record represents the cancelled, unstarted call;
            # preceding AGENT/ENGINE queries describe real solver invocations.
            controller.trace.final_queries = controller.trace.final_queries[:-1]
        error_record = ExperimentErrorRecord(
            puzzle_id=puzzle.id,
            configuration=configuration,
            outcome=RunOutcome.TIMEOUT.value,
            error_type=type(err).__name__,
            message=("Whole-run budget expired before the next SAT call"
                     if budget_expired_before_sat else str(err)),
        )
    except Exception as err:
        controller.trace.outcome = RunOutcome.ERROR
        error_record = ExperimentErrorRecord(
            puzzle_id=puzzle.id,
            configuration=configuration,
            outcome=RunOutcome.ERROR.value,
            error_type=type(err).__name__,
            message=str(err),
        )

    runtime_seconds = max(0.0, active_clock() - start)
    trace = controller.trace
    outcome_enum = trace.outcome if trace.outcome is not None else RunOutcome.ERROR
    outcome_str = outcome_enum.value
    primary_variables = puzzle.size * puzzle.size
    deduction_steps = len(trace.steps)

    if outcome_enum is RunOutcome.ERROR:
        # Do not report a partial query prefix as complete run totals on unexpected errors.
        row = ExperimentRow(
            puzzle_id=puzzle.id,
            size=puzzle.size,
            configuration=configuration,
            outcome=outcome_str,
            primary_variables=primary_variables,
            peak_auxiliary_variables=None,
            initial_clauses=tracker.initial_clauses,
            peak_clauses=None,
            sat_calls=None,
            decisions=None,
            propagations=None,
            backtracks=None,
            deduction_steps=deduction_steps,
            runtime_seconds=runtime_seconds,
        )
        return SingleRunResult(row=row, trace=trace, error=error_record, puzzle=puzzle)

    queries = _all_trace_queries(trace)
    row = ExperimentRow(
        puzzle_id=puzzle.id,
        size=puzzle.size,
        configuration=configuration,
        outcome=outcome_str,
        primary_variables=primary_variables,
        peak_auxiliary_variables=tracker.peak_auxiliary_variables,
        initial_clauses=tracker.initial_clauses,
        peak_clauses=tracker.peak_clauses,
        sat_calls=len(queries),
        decisions=sum(q.stats.decisions for q in queries),
        propagations=sum(q.stats.propagations for q in queries),
        backtracks=sum(q.stats.backtracks for q in queries),
        deduction_steps=deduction_steps,
        runtime_seconds=runtime_seconds,
    )
    return SingleRunResult(row=row, trace=trace, error=error_record, puzzle=puzzle)


def run_puzzle_path(
    path: Path | str,
    *,
    configuration: str = "default",
    sat_timeout_seconds: float | None = None,
    run_timeout_seconds: float | None = None,
    encoder: StateEncoder = encode_public_state,
    sat_solver: SatSolver = solve,
    clock: Callable[[], float] | None = None,
) -> SingleRunResult:
    """Load a puzzle outside gameplay timing and run it; preserve load failures as ERROR rows."""
    _validate_configuration(configuration)
    _validate_optional_timeout(sat_timeout_seconds, "sat_timeout_seconds")
    _validate_optional_timeout(run_timeout_seconds, "run_timeout_seconds")
    path_obj = Path(path)
    try:
        puzzle = load_puzzle(path_obj)
    except Exception as err:
        puzzle_id = path_obj.stem or str(path_obj)
        error_record = ExperimentErrorRecord(
            puzzle_id=puzzle_id,
            configuration=configuration,
            outcome=RunOutcome.ERROR.value,
            error_type=type(err).__name__,
            message=f"Load failed: {err}",
        )
        row = ExperimentRow(
            puzzle_id=puzzle_id,
            size=None,
            configuration=configuration,
            outcome=RunOutcome.ERROR.value,
            primary_variables=None,
            peak_auxiliary_variables=None,
            initial_clauses=None,
            peak_clauses=None,
            sat_calls=None,
            decisions=None,
            propagations=None,
            backtracks=None,
            deduction_steps=None,
            runtime_seconds=None,
        )
        return SingleRunResult(row=row, trace=None, error=error_record)

    return run_single_puzzle(
        puzzle,
        configuration=configuration,
        sat_timeout_seconds=sat_timeout_seconds,
        run_timeout_seconds=run_timeout_seconds,
        encoder=encoder,
        sat_solver=sat_solver,
        clock=clock,
    )


def measure_uniqueness(
    puzzle: Puzzle,
    *,
    sat_timeout_seconds: float | None = None,
) -> UniquenessRow:
    """Measure offline full-clue uniqueness without hidden labels or gameplay state."""
    if not isinstance(puzzle, Puzzle):
        raise TypeError(f"Expected Puzzle instance, got {type(puzzle).__name__}")
    _validate_optional_timeout(sat_timeout_seconds, "sat_timeout_seconds")

    clues = tuple(card.hidden_clue for card in puzzle.cards)
    full_cnf = encode_clues(clues, puzzle.size)

    try:
        report = check_uniqueness_detailed(full_cnf, timeout_seconds=sat_timeout_seconds)
    except UniquenessTimeoutError as err:
        completed = err.completed_results
        return UniquenessRow(
            puzzle_id=puzzle.id,
            size=puzzle.size,
            status=RunOutcome.TIMEOUT.value,
            primary_variables=full_cnf.primary_count,
            auxiliary_variables=full_cnf.auxiliary_count,
            full_clue_clauses=len(full_cnf.clauses),
            sat_calls=len(completed) + 1,
            decisions=sum(r.stats.decisions for r in completed) + err.stats.decisions,
            propagations=sum(r.stats.propagations for r in completed) + err.stats.propagations,
            backtracks=sum(r.stats.backtracks for r in completed) + err.stats.backtracks,
            solver_runtime_seconds=(
                sum(r.stats.runtime_seconds for r in completed) + err.stats.runtime_seconds
            ),
        )

    completed = (report.first,) if report.second is None else (report.first, report.second)
    return UniquenessRow(
        puzzle_id=puzzle.id,
        size=puzzle.size,
        status=report.status.value,
        primary_variables=full_cnf.primary_count,
        auxiliary_variables=full_cnf.auxiliary_count,
        full_clue_clauses=len(full_cnf.clauses),
        sat_calls=len(completed),
        decisions=sum(r.stats.decisions for r in completed),
        propagations=sum(r.stats.propagations for r in completed),
        backtracks=sum(r.stats.backtracks for r in completed),
        solver_runtime_seconds=sum(r.stats.runtime_seconds for r in completed),
    )


def write_results_csv(rows: Sequence[ExperimentRow], path: Path | str) -> None:
    """Write results.csv in UTF-8 using csv.DictWriter and the exact v1 header order."""
    path_obj = Path(path)
    path_obj.parent.mkdir(parents=True, exist_ok=True)
    with path_obj.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=CSV_FIELDNAMES, lineterminator="\n")
        writer.writeheader()
        for row in rows:
            writer.writerow(row.to_csv_dict())


def write_uniqueness_csv(rows: Sequence[UniquenessRow], path: Path | str) -> None:
    """Write offline full-clue uniqueness metrics to a separate UTF-8 CSV file."""
    path_obj = Path(path)
    path_obj.parent.mkdir(parents=True, exist_ok=True)
    with path_obj.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(
            handle, fieldnames=UNIQUENESS_CSV_FIELDNAMES, lineterminator="\n"
        )
        writer.writeheader()
        for row in rows:
            writer.writerow(row.to_csv_dict())


def write_run_metadata(metadata: RunMetadata, path: Path | str) -> None:
    """Write run_metadata.json in UTF-8."""
    path_obj = Path(path)
    path_obj.parent.mkdir(parents=True, exist_ok=True)
    content = json.dumps(metadata.to_dict(), ensure_ascii=False, indent=2, allow_nan=False)
    path_obj.write_text(content + "\n", encoding="utf-8")


def _detect_git_commit() -> str | None:
    try:
        completed = subprocess.run(
            ["git", "rev-parse", "HEAD"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=5,
            check=False,
        )
        if completed.returncode == 0:
            commit = completed.stdout.strip()
            return commit or None
    except Exception:
        pass
    return None


def _detect_git_dirty() -> bool | None:
    """Record whether HEAD alone identifies this working tree; None without Git."""
    try:
        completed = subprocess.run(
            ["git", "status", "--porcelain", "--untracked-files=normal"],
            cwd=ROOT, capture_output=True, text=True, encoding="utf-8",
            timeout=5, check=False,
        )
        if completed.returncode == 0:
            return bool(completed.stdout.strip())
    except (OSError, subprocess.SubprocessError):
        pass
    return None


def run_experiment_suite(
    puzzle_paths: Sequence[Path | str],
    *,
    out_dir: Path | str,
    configuration: str = "default",
    run_id: str | None = None,
    sat_timeout_seconds: float | None = None,
    run_timeout_seconds: float | None = None,
    trace_dir: Path | str | None = None,
    uniqueness_csv_path: Path | str | None = None,
    require_clean_source: bool = False,
    encoder: StateEncoder = encode_public_state,
    sat_solver: SatSolver = solve,
    clock: Callable[[], float] | None = None,
) -> tuple[list[SingleRunResult], RunMetadata]:
    """Run a batch of puzzles and write results.csv + run_metadata.json to out_dir."""
    if not puzzle_paths:
        raise ValueError("puzzle_paths must not be empty")
    _validate_configuration(configuration)
    _validate_optional_timeout(sat_timeout_seconds, "sat_timeout_seconds")
    _validate_optional_timeout(run_timeout_seconds, "run_timeout_seconds")

    source_commit = _detect_git_commit()
    source_dirty = _detect_git_dirty()
    if require_clean_source and (source_commit is None or source_dirty is not False):
        raise ValueError("Measurements require a clean Git working tree with a committed runner")

    out_path = Path(out_dir)
    out_path.mkdir(parents=True, exist_ok=True)
    trace_out = Path(trace_dir) if trace_dir is not None else None
    if trace_out is not None:
        trace_out.mkdir(parents=True, exist_ok=True)

    now_iso = datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")
    effective_run_id = run_id if (run_id and run_id.strip()) else f"run-{configuration}"

    results: list[SingleRunResult] = []
    errors: list[ExperimentErrorRecord] = []
    uniqueness_rows: list[UniquenessRow] = []

    for puzzle_path in puzzle_paths:
        result = run_puzzle_path(
            puzzle_path,
            configuration=configuration,
            sat_timeout_seconds=sat_timeout_seconds,
            run_timeout_seconds=run_timeout_seconds,
            encoder=encoder,
            sat_solver=sat_solver,
            clock=clock,
        )
        results.append(result)
        if result.error is not None:
            errors.append(result.error)
        if trace_out is not None and result.trace is not None:
            write_trace(result.trace, trace_out / f"{result.row.puzzle_id}.json")
        if uniqueness_csv_path is not None and result.puzzle is None:
            uniqueness_rows.append(_failed_uniqueness_row(result.row.puzzle_id, None))
        elif uniqueness_csv_path is not None:
            try:
                offline = measure_uniqueness(
                    result.puzzle, sat_timeout_seconds=sat_timeout_seconds
                )
            except Exception as err:
                uniqueness_rows.append(
                    _failed_uniqueness_row(result.row.puzzle_id, result.row.size)
                )
                errors.append(ExperimentErrorRecord(
                    result.row.puzzle_id, configuration, RunOutcome.ERROR.value,
                    type(err).__name__, f"Offline uniqueness failed: {err}",
                ))
            else:
                uniqueness_rows.append(offline)
                if offline.status == RunOutcome.TIMEOUT.value:
                    errors.append(ExperimentErrorRecord(
                        result.row.puzzle_id, configuration, RunOutcome.TIMEOUT.value,
                        "UniquenessTimeoutError", "Offline uniqueness exceeded its SAT time limit",
                    ))

    rows = [res.row for res in results]
    metadata = RunMetadata(
        run_id=effective_run_id,
        created_at=now_iso,
        git_commit=source_commit,
        git_dirty=source_dirty,
        python_version=platform.python_version(),
        platform=platform.platform(),
        configuration=configuration,
        puzzle_ids=tuple(row.puzzle_id for row in rows),
        sat_timeout_seconds=sat_timeout_seconds,
        run_timeout_seconds=run_timeout_seconds,
        errors=tuple(errors),
    )

    write_results_csv(rows, out_path / "results.csv")
    write_run_metadata(metadata, out_path / "run_metadata.json")
    if uniqueness_csv_path is not None:
        write_uniqueness_csv(uniqueness_rows, uniqueness_csv_path)

    return results, metadata


def _positive_seconds_arg(value: str) -> float:
    try:
        seconds = float(value)
    except ValueError as err:
        raise argparse.ArgumentTypeError("must be a finite positive number") from err
    if not isfinite(seconds) or seconds <= 0:
        raise argparse.ArgumentTypeError("must be a finite positive number")
    return seconds


def _nonempty_str_arg(value: str) -> str:
    if not value.strip():
        raise argparse.ArgumentTypeError("must be a nonempty string")
    return value


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Run Griductive Solver experiments and export results.csv + run_metadata.json."
    )
    parser.add_argument(
        "--puzzles",
        nargs="+",
        type=Path,
        help="Puzzle JSON files to run (default: all *.json in data/puzzles/)",
    )
    parser.add_argument(
        "--out-dir",
        type=Path,
        default=DEFAULT_OUTPUT_DIR,
        help="Output directory for results.csv and run_metadata.json",
    )
    parser.add_argument(
        "--configuration",
        type=_nonempty_str_arg,
        default="default",
        help="Configuration label recorded in results.csv and run_metadata.json",
    )
    parser.add_argument(
        "--run-id",
        type=_nonempty_str_arg,
        default=None,
        help="Run identifier for run_metadata.json",
    )
    parser.add_argument(
        "--sat-timeout",
        type=_positive_seconds_arg,
        default=None,
        metavar="SECONDS",
        help="Per-call SAT timeout in seconds (default: unlimited)",
    )
    parser.add_argument(
        "--run-timeout",
        type=_positive_seconds_arg,
        default=None,
        metavar="SECONDS",
        help="Whole-run gameplay timeout per puzzle in seconds (default: unlimited)",
    )
    parser.add_argument(
        "--trace-dir",
        type=Path,
        default=None,
        help="Optional directory to export per-puzzle DeductionTrace JSON files",
    )
    parser.add_argument(
        "--uniqueness-out",
        type=Path,
        default=None,
        help="Optional CSV path to export separate offline full-clue uniqueness metrics",
    )
    parser.add_argument(
        "--require-clean-source", action="store_true",
        help="Refuse measurement without a clean, committed Git working tree",
    )
    args = parser.parse_args(argv)

    if args.puzzles:
        puzzle_paths = list(args.puzzles)
    else:
        puzzle_paths = sorted(DEFAULT_PUZZLES_DIR.glob("*.json"))

    if not puzzle_paths:
        print("ERROR: No puzzle files found to run.", file=sys.stderr)
        return 1

    try:
        results, metadata = run_experiment_suite(
            puzzle_paths,
            out_dir=args.out_dir,
            configuration=args.configuration,
            run_id=args.run_id,
            sat_timeout_seconds=args.sat_timeout,
            run_timeout_seconds=args.run_timeout,
            trace_dir=args.trace_dir,
            uniqueness_csv_path=args.uniqueness_out,
            require_clean_source=args.require_clean_source,
        )
    except Exception as err:
        print(f"ERROR running experiments: {type(err).__name__}: {err}", file=sys.stderr)
        return 1

    for res in results:
        row = res.row
        print(
            f"{row.puzzle_id} ({row.configuration}): {row.outcome} | "
            f"steps={row.deduction_steps} sat_calls={row.sat_calls} "
            f"clauses={row.initial_clauses}->{row.peak_clauses} "
            f"time={row.runtime_seconds if row.runtime_seconds is not None else 'N/A'}"
        )
    for error in metadata.errors:
        print(f"{error.outcome}: {error.puzzle_id}: {error.message}", file=sys.stderr)

    return 0 if (all(r.row.outcome == RunOutcome.SOLVED.value for r in results)
                 and not metadata.errors) else 1


if __name__ == "__main__":
    raise SystemExit(main())
