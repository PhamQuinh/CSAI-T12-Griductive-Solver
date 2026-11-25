"""Read-only English presentation of public gameplay and Agent traces."""

from dataclasses import dataclass

from griductive.agent.trace import DeductionTrace, SatQuery
from griductive.core.models import Clue, PublicState, Verdict
from griductive.core.variables import ordered_cells

from .presentation import clue_cells, format_clue


@dataclass(frozen=True)
class GameplayTraceEvent:
    """One public GUI action; separate from the controller's Agent trace."""

    source: str
    status: str
    queries: tuple[SatQuery, ...]
    cell: str | None = None
    verdict: Verdict | None = None
    active_clue_ids: tuple[str, ...] = ()
    revealed_clue: Clue | None = None


def format_gameplay_trace(puzzle_id: str, initial: PublicState,
                          events: tuple[GameplayTraceEvent, ...],
                          *, show_sat_details: bool = False) -> str:
    """Show concise public deductions, with optional full SAT query detail."""
    cells = {index: cell for index, cell in enumerate(ordered_cells(initial.size), 1)}
    variables = {cell: index for index, cell in cells.items()}

    def assumption_text(assumptions: tuple[int, ...]) -> str:
        return ", ".join(
            f"{cells[abs(literal)]}={'Criminal' if literal > 0 else 'Innocent'}"
            if abs(literal) in cells else str(literal)
            for literal in assumptions
        ) or "consistency check"

    def decisive_line(event: GameplayTraceEvent) -> str | None:
        if event.cell is not None and event.verdict is not None:
            variable = variables.get(event.cell)
            if variable is not None:
                submitted = variable if event.verdict is Verdict.CRIMINAL else -variable
                if event.status == "ACCEPTED":
                    target = -submitted
                    prefix = "Proof"
                elif event.status == "CONTRADICTED":
                    target = submitted
                    prefix = "Rejection"
                else:
                    target = None
                    prefix = ""
                if target is not None:
                    for query in event.queries:
                        if query.assumptions == (target,) and query.outcome.value == "UNSAT":
                            return f"  {prefix}: KB + {assumption_text(query.assumptions)} → UNSAT"
                if event.status == "NOT_PROVABLE":
                    satisfiable = {query.assumptions for query in event.queries
                                   if query.outcome.value == "SAT"}
                    if (submitted,) in satisfiable and (-submitted,) in satisfiable:
                        return "  Both verdicts remain possible (SAT)."
        if event.status == "TIMEOUT":
            for query in event.queries:
                if query.outcome.value == "TIMEOUT":
                    return f"  SAT query timed out: {assumption_text(query.assumptions)}"
        for query in event.queries:
            if not query.assumptions and query.outcome.value in ("SAT", "UNSAT"):
                label = "Final check" if event.cell is None else "KB consistency"
                return f"  {label}: KB → {query.outcome.value}"
        return None

    def query_lines(queries: tuple[SatQuery, ...]) -> list[str]:
        lines = []
        for number, query in enumerate(queries, 1):
            stats = query.stats
            lines.append(f"    Query {number}: {query.caller.value} | "
                         f"{assumption_text(query.assumptions)} → {query.outcome.value}")
            lines.append(f"      decisions {stats.decisions}, propagations {stats.propagations}, "
                         f"backtracks {stats.backtracks}, {stats.runtime_seconds:.6f} s")
        return lines

    lines = [f"Deduction trace: {puzzle_id}", "Initial public clues:"]
    if initial.revealed_clues:
        for (cell, verdict), clue in zip(initial.known_verdicts, initial.revealed_clues):
            lines.append(f"  {cell} · {verdict.value} | {clue.id}: {format_clue(clue, initial)}")
    else:
        lines.append("  None")

    step_number = 0
    for event in events:
        lines.append("")
        if event.cell is None:
            lines.append(f"{event.source} outcome: {event.status}")
            lines.append(f"  Final SAT queries: {len(event.queries)}")
            decisive = decisive_line(event)
            if decisive is not None:
                lines.append(decisive)
        else:
            step_number += 1
            lines.append(f"Step {step_number}: {event.source} | {event.cell} | {event.verdict.value}")
            lines.append(f"  Result: {event.status}")
            lines.append("  Active public clues: " + (", ".join(event.active_clue_ids) or "None"))
            lines.append(f"  SAT queries: {len(event.queries)}")
            decisive = decisive_line(event)
            if decisive is not None:
                lines.append(decisive)
            if event.revealed_clue is not None:
                clue = event.revealed_clue
                lines.append(f"  New clue: {clue.id} | {format_clue(clue, initial)}")
                lines.append("  References: " + (", ".join(clue_cells(clue, initial.size)) or "None"))
            else:
                lines.append("  Knowledge base: unchanged")
        if show_sat_details:
            lines.extend(query_lines(event.queries))
    return "\n".join(lines)


def format_summary(state: PublicState | None, trace: DeductionTrace | None,
                   outcome: str | None = None) -> str:
    """Summarize only the public board and the current controller trace."""
    if state is None or trace is None:
        return "Summary: No puzzle loaded"
    result = outcome or (trace.outcome.value if trace.outcome else "Not finished")
    queries = sum(len(step.queries) for step in trace.steps) + len(trace.final_queries)
    return (f"Summary: {result} | Revealed {len(state.known_verdicts)}/{state.size ** 2}"
            f" | Agent steps {len(trace.steps)} | Auto Solve SAT queries {queries}")


@dataclass(frozen=True)
class AutoSolveMetrics:
    """Measured values from one controller trace; manual and Hint calls are excluded."""

    outcome: str
    agent_steps: int
    sat_calls: int
    decisions: int
    propagations: int
    backtracks: int
    total_sat_seconds: float


def collect_auto_metrics(trace: DeductionTrace, outcome: str | None = None) -> AutoSolveMetrics:
    """Aggregate observed SAT calls without rerunning the solver."""
    queries = [query for step in trace.steps for query in step.queries]
    queries.extend(trace.final_queries)
    result = outcome or (trace.outcome.value if trace.outcome else "Not finished")
    return AutoSolveMetrics(
        result, len(trace.steps), len(queries),
        sum(q.stats.decisions for q in queries),
        sum(q.stats.propagations for q in queries),
        sum(q.stats.backtracks for q in queries),
        sum(q.stats.runtime_seconds for q in queries),
    )


def format_trace(trace: DeductionTrace) -> str:
    """Include terminal queries even when there were no accepted reveals."""
    cells = {variable: cell for cell, variable in trace.variable_map.items()}

    def query_line(index: int, query: SatQuery) -> str:
        assumptions = ", ".join(
            f"{cells[abs(literal)]}={'Criminal' if literal > 0 else 'Innocent'}"
            if abs(literal) in cells else str(literal)
            for literal in query.assumptions
        ) or "none (consistency check)"
        stats = query.stats
        return (f"  Query {index}: {query.caller.value} | assumptions: {assumptions} | {query.outcome.value}"
                f" | decisions {stats.decisions}, propagations {stats.propagations},"
                f" backtracks {stats.backtracks}, {stats.runtime_seconds:.6f} s")

    count = sum(len(step.queries) for step in trace.steps) + len(trace.final_queries)
    lines = [f"Controller DeductionTrace: {trace.puzzle_id}",
             f"Accepted Agent steps: {len(trace.steps)} | SAT queries: {count}",
             "Manual submissions and Hint are not deduction steps.",
             f"Run outcome: {trace.outcome.value if trace.outcome else 'Not finished'}"]
    if not trace.steps:
        lines += ["", "No accepted Agent reveal steps."]
    for step in trace.steps:
        lines += ["", f"Step {step.step}: {step.cell} | {step.verdict.value}",
                  "Active public clues: " + (", ".join(step.active_clue_ids) or "None"),
                  f"Newly revealed clue: {step.revealed_clue.id} | {format_clue(step.revealed_clue, trace.initial_state)}",
                  f"SAT queries: {len(step.queries)}"]
        lines.extend(query_line(index, query) for index, query in enumerate(step.queries, 1))
    lines += ["", f"Final queries: {len(trace.final_queries)}"]
    lines.extend(query_line(index, query) for index, query in enumerate(trace.final_queries, 1))
    lines += [f"Run outcome: {trace.outcome.value if trace.outcome else 'Not finished'}"]
    return "\n".join(lines)
