"""Launch the Griductive GUI, or check module imports without opening a window."""

import argparse
from importlib import import_module


MODULES = (
    "core.models", "core.errors", "core.variables", "core.regions",
    "game.models", "game.loader", "game.engine",
    "logic.cnf", "logic.encoder", "logic.semantics", "logic.uniqueness",
    "sat.dpll", "agent.solver", "agent.trace", "application.controller", "gui.app",
)


def main() -> int:
    parser = argparse.ArgumentParser(description="Griductive Solver")
    parser.add_argument("--check", action="store_true", help="Check module imports only")
    args = parser.parse_args()
    if args.check:
        for name in MODULES:
            import_module(f"griductive.{name}")
        print(f"OK: {len(MODULES)} modules imported. Import check only; no solver/game execution.")
        return 0
    from griductive.gui.app import launch

    launch()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
