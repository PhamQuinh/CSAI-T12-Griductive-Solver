"""Construct complete GUI sessions and describe load errors safely."""

from dataclasses import dataclass
from pathlib import Path

from griductive.agent.solver import LogicAgent
from griductive.application.controller import GameController
from griductive.core.errors import PuzzleValidationError
from griductive.game.engine import GameEngine
from griductive.game.loader import load_puzzle


SOURCE_DIR = Path(__file__).resolve().parents[2]
DATA_DIR = (SOURCE_DIR / "data" / "puzzles" if (SOURCE_DIR / "data" / "puzzles").is_dir()
            else SOURCE_DIR.parent / "data" / "puzzles")


@dataclass(frozen=True)
class Session:
    puzzle_id: str
    path: Path
    engine: GameEngine
    controller: GameController


def create_session(path: Path) -> Session:
    """Build the whole candidate before the application replaces its session."""
    puzzle = load_puzzle(path)
    agent = LogicAgent()
    engine = GameEngine(puzzle, classify_public=agent.classify)
    controller = GameController(engine, agent, puzzle_id=puzzle.id)
    return Session(puzzle.id, path, engine, controller)


def load_error_reason(error: Exception) -> str:
    """Do not echo loader exceptions which may contain unrevealed clue data."""
    if isinstance(error, FileNotFoundError):
        return "The file was not found."
    if isinstance(error, PermissionError):
        return "The file could not be read because access was denied."
    if isinstance(error, UnicodeError):
        return "The file must use UTF-8 text."
    if isinstance(error, PuzzleValidationError):
        if str(error).startswith("Malformed JSON:"):
            return "The file contains malformed JSON."
        return "Puzzle validation failed. Check the schema, coordinates, regions and clue consistency."
    if isinstance(error, OSError):
        return "The file could not be read."
    return "The puzzle session could not be initialized."
