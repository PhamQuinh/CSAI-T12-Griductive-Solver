"""CNF data only. Positive integers are variables; negative integers are negations."""

from dataclasses import dataclass

Literal = int
Clause = tuple[Literal, ...]


@dataclass(frozen=True)
class CNF:
    clauses: tuple[Clause, ...]
    primary_count: int
    auxiliary_count: int = 0

    @property
    def variable_count(self) -> int:
        return self.primary_count + self.auxiliary_count
