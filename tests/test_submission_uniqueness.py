"""Independent SAT-based uniqueness check of the submission puzzles (Task B).

For every puzzle listed in data/puzzles/submission.txt (one JSON file name per
line; blank lines and lines starting with # are ignored) this verifies, using
the FULL clue set and never the hidden labels as constraints:

  1. the stored solution satisfies every clue (direct semantics, no CNF);
  2. the encoded CNF accepts the stored solution;
  3. flipping any single character makes the CNF unsatisfiable;
  4. check_uniqueness_detailed reports UNIQUE (blocking clause over primary
     variables only), and the first model equals the stored solution.

Check 3 is necessary but not sufficient for uniqueness; check 4 is the proof.
The submission set must contain two puzzles of each size 3x3, 4x4 and 5x5.

Run as tests:    python -m pytest tests/test_submission_uniqueness.py -v
Print a table:   python tests/test_submission_uniqueness.py [puzzle.json ...]
                 (set PYTHONPATH=Source when running it as a script)
"""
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
SUBMISSION_LIST = PUZZLE_DIR / "submission.txt"
SAT_TIMEOUT_SECONDS = 30.0  # offline verification; official gameplay runs use 5 s


def read_submission_list(list_path: Path = SUBMISSION_LIST) -> list[Path]:
    paths = []
    for line in list_path.read_text(encoding="utf-8").splitlines():
        name = line.strip()
        if name and not name.startswith("#"):
            paths.append(PUZZLE_DIR / name)
    return paths


def verify_puzzle(path: Path, timeout_seconds: float = SAT_TIMEOUT_SECONDS) -> dict:
    """Run all four checks on one puzzle and return the findings (no assertions)."""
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


@unittest.skipUnless(SUBMISSION_LIST.exists(), "data/puzzles/submission.txt does not exist yet")
class SubmissionUniquenessTests(unittest.TestCase):
    def test_submission_set_has_two_puzzles_per_size(self):
        sizes = Counter(load_puzzle(p).size for p in read_submission_list())
        self.assertEqual(dict(sizes), {3: 2, 4: 2, 5: 2})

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