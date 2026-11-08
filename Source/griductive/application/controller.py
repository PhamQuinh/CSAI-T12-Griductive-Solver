"""Coordinate engine and agent without giving hidden data to the agent.

This is a contract, not an implemented deduction loop. Call the engine's public
snapshot and submit methods only; never inspect its private puzzle fields.
"""

from griductive.agent.solver import LogicAgent, MoveDecision
from griductive.agent.trace import DeductionStep
from griductive.game.engine import GameEngine


class GameController:
    def __init__(self, engine: GameEngine, agent: LogicAgent) -> None:
        self.engine = engine
        self.agent = agent
        self.trace: list[DeductionStep] = []

    def hint(self) -> MoveDecision:
        """Classify a public snapshot; do not submit, reveal, or append a reveal step."""
        raise NotImplementedError("Get a provable hint without changing game state")

    def step(self) -> MoveDecision:
        """Perform at most one accepted reveal and record its queries and new clue.

        Return the attempted FORCED decision after acceptance, or the terminal
        status when no move is available. A rejected supposedly proved move is
        an integration/stale-state error; do not log it as an accepted reveal.
        Auto Solve repeatedly calls step until a terminal decision is returned.

        Engine.submit now returns SubmissionResult. Use its status, queries and
        revealed_clue; never inspect private Engine state. If Engine times out,
        final_queries includes the Agent decision's queries plus the exception's
        ENGINE queries exactly once. If Agent times out, use its exception's
        queries only. The timeout's stats is already in its last query record.
        """
        raise NotImplementedError("Implement the shared public-state deduction loop")
