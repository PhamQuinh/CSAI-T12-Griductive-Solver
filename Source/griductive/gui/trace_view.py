"""Read-only English presentation of the controller's public trace; no SAT calls."""

from griductive.agent.trace import DeductionTrace, SatQuery

from .presentation import format_clue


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
