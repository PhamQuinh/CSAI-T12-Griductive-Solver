"""Independent SAT-based verification of the six submission puzzles (Task B).

data/puzzles/submission.txt lists the submission set: one JSON file name per
line (blank lines and lines starting with # are ignored). Two tests:

  1. the list is exactly six distinct puzzles (six entries, every file exists,
     no repeated file name, no repeated puzzle id) with two puzzles of each
     size 3x3, 4x4 and 5x5;
  2. every listed puzzle is verified using the FULL clue set as constraints:
       a. the stored solution satisfies every clue (direct semantics, no CNF);
       b. the encoded CNF accepts the stored solution;
       c. flipping any single character makes the CNF unsatisfiable;
       d. check_uniqueness_detailed reports UNIQUE (the first model is blocked
          over the PRIMARY variables only, then the CNF is solved again), and
          the first model equals the stored solution.
     The stored solution is only compared against (a, b, c, d) and never used
     as a constraint when proving uniqueness. Check c is a necessary extra
     check; check d is the proof.

A missing list or a missing puzzle file is an error, never a skip.

Run as tests:    python -m unittest discover -s tests -p "test_submission_uniqueness.py" -v
Print a table:   python tests/test_submission_uniqueness.py [puzzle.json ...]
                 (set PYTHONPATH=Source when running it as a script)
To try another list without editing files, set SUBMISSION_LIST to its path.
"""
import os
import sys
import unittest
from collections import Counter
from pathlib import Path

from griductive.core.models import Verdict
from griductive.core.variables import cell_to_variable
from griductive.game.loader import load_puzzle
from griductive.logic.encoder import encode_clues
from griductive.logic.semantics import evaluate_clue
from griductive.logic.uniqueness import Uniqueness, check_uniqueness_detailed
from griductive.sat.dpll import solve

ROOT = Path(__file__).resolve().parents[1]
PUZZLE_DIR = ROOT / "data" / "puzzles"
SUBMISSION_LIST = Path(os.environ.get("SUBMISSION_LIST", PUZZLE_DIR / "submission.txt"))
SAT_TIMEOUT_SECONDS = 30.0  # offline verification; official gameplay runs use 5 s


def read_submission_names(list_path: Path = SUBMISSION_LIST) -> list[str]:
    """File names exactly as listed (no de-duplication). Raises if the list is missing."""
    names = []
    for line in list_path.read_text(encoding="utf-8-sig").splitlines():
        name = line.strip()
        if name and not name.startswith("#"):
            names.append(name)
    return names


def read_submission_list(list_path: Path = SUBMISSION_LIST) -> list[Path]:
    return [PUZZLE_DIR / name for name in read_submission_names(list_path)]


def verify_puzzle(path: Path, timeout_seconds: float = SAT_TIMEOUT_SECONDS) -> dict:
    """Run checks a-d on one puzzle and return the findings (no assertions)."""
    puzzle = load_puzzle(path)
    size = puzzle.size
    solution = {c.character.cell: c.hidden_status is Verdict.CRIMINAL for c in puzzle.cards}
    clues = tuple(c.hidden_clue for c in puzzle.cards)
    cnf = encode_clues(clues, size)
    var_of = {cell: cell_to_variable(cell, size) for cell in solution}

    covers_board = len(var_of) == size * size == cnf.primary_count
    violated = [clue.id for clue in clues if not evaluate_clue(clue, solution, size)]

    assumptions = tuple(v if solution[c] else -v for c, v in var_of.items())
    consistent = solve(cnf, assumptions, timeout_seconds=timeout_seconds).satisfiable

    flips_still_sat = []
    for cell, var in var_of.items():
        flipped = tuple(-lit if abs(lit) == var else lit for lit in assumptions)
        if solve(cnf, flipped, timeout_seconds=timeout_seconds).satisfiable:
            flips_still_sat.append(cell)

    report = check_uniqueness_detailed(cnf, timeout_seconds=timeout_seconds)
    first = report.first.assignment
    first_matches = first is not None and all(first[v] == solution[c] for c, v in var_of.items())
    second_diff = []
    if report.second is not None and report.second.satisfiable:
        second = report.second.assignment
        second_diff = [c for c, v in var_of.items() if second[v] != first[v]]

    calls = [report.first] + ([report.second] if report.second is not None else [])
    return {
        "id": puzzle.id, "size": size, "covers_board": covers_board,
        "clauses": len(cnf.clauses), "auxiliary": cnf.auxiliary_count,
        "violated_clues": violated, "stored_solution_satisfies_cnf": consistent,
        "flips_still_satisfiable": flips_still_sat, "status": report.status,
        "first_model_matches_solution": first_matches, "second_model_differs_at": second_diff,
        "sat_calls": len(calls),
        "decisions": sum(r.stats.decisions for r in calls),
        "propagations": sum(r.stats.propagations for r in calls),
        "backtracks": sum(r.stats.backtracks for r in calls),
        "runtime_seconds": sum(r.stats.runtime_seconds for r in calls),
    }


class SubmissionUniquenessTests(unittest.TestCase):
    def test_submission_list_is_exactly_the_six_distinct_puzzles(self):
        names = read_submission_names()
        self.assertEqual(len(names), 6, f"the list must name exactly six puzzles: {names}")
        lowered = [name.lower() for name in names]
        self.assertEqual(len(set(lowered)), len(lowered), f"a puzzle file is listed twice: {names}")
        for name in names:
            self.assertEqual(Path(name).name, name, f"use bare file names, not paths: {name}")
            self.assertTrue((PUZZLE_DIR / name).is_file(), f"{name} does not exist in data/puzzles")
        puzzles = [load_puzzle(PUZZLE_DIR / name) for name in names]
        ids = [puzzle.id for puzzle in puzzles]
        self.assertEqual(len(set(ids)), len(ids), f"two files share a puzzle id: {ids}")
        sizes = Counter(puzzle.size for puzzle in puzzles)
        self.assertEqual(dict(sizes), {3: 2, 4: 2, 5: 2}, f"need two puzzles per size, got {dict(sizes)}")

    def test_every_submission_puzzle_is_unique_and_matches_stored_solution(self):
        for path in read_submission_list():
            with self.subTest(puzzle=path.name):
                r = verify_puzzle(path)
                self.assertTrue(r["covers_board"], "cards must cover every cell")
                self.assertEqual(r["violated_clues"], [], "clue false under stored solution")
                self.assertTrue(r["stored_solution_satisfies_cnf"])
                self.assertEqual(r["flips_still_satisfiable"], [],
                                 "flipping this single cell still satisfies all clues")
                self.assertEqual(
                    r["status"], Uniqueness.UNIQUE,
                    f"second solution differs at {r['second_model_differs_at']}")
                self.assertTrue(r["first_model_matches_solution"])


def main(argv: list[str]) -> int:
    paths = [Path(a) for a in argv] or read_submission_list()
    header = ("puzzle", "N", "status", "clauses", "aux", "sat", "dec", "prop", "back", "sec", "problems")
    print(" | ".join(header))
    bad = 0
    for path in paths:
        r = verify_puzzle(path)
        problems = []
        if not r["covers_board"]: problems.append("cards do not cover the board")
        if r["violated_clues"]: problems.append(f"false clues {r['violated_clues']}")
        if not r["stored_solution_satisfies_cnf"]: problems.append("CNF rejects stored solution")
        if r["flips_still_satisfiable"]: problems.append(f"flip still SAT {r['flips_still_satisfiable']}")
        if r["status"] is not Uniqueness.UNIQUE:
            problems.append(f"{r['status'].value}, 2nd solution differs at {r['second_model_differs_at']}")
        if not r["first_model_matches_solution"]: problems.append("first model != stored solution")
        bad += bool(problems)
        print(" | ".join(str(x) for x in (
            r["id"], r["size"], r["status"].value, r["clauses"], r["auxiliary"], r["sat_calls"],
            r["decisions"], r["propagations"], r["backtracks"], f"{r['runtime_seconds']:.4f}",
            "; ".join(problems) or "OK")))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))