"""Controllable clock for deterministic deadline tests (patch it over perf_counter)."""


class FakeClock:
    """Every call advances time by `step` seconds; change `step` mid-test if needed."""

    def __init__(self, step: float = 0.0) -> None:
        self.now = 0.0
        self.step = step

    def __call__(self) -> float:
        self.now += self.step
        return self.now