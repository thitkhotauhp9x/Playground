from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass, field
from enum import StrEnum
from typing import Generic, Protocol, TypeVar

ProblemT = TypeVar("ProblemT")
StateT = TypeVar("StateT")


class NodeStatus(StrEnum):
    PENDING = "pending"
    EXPANDED = "expanded"
    SOLUTION = "solution"
    DEAD_END = "dead_end"


@dataclass(frozen=True, slots=True)
class Candidate(Generic[StateT]):
    state: StateT
    thought: str


@dataclass(frozen=True, slots=True)
class Evaluation:
    score: float
    rationale: str = ""


@dataclass(frozen=True, slots=True)
class ValidationResult:
    valid: bool
    reason: str = ""


@dataclass(slots=True)
class SearchNode(Generic[StateT]):
    node_id: str
    state: StateT
    parent_id: str | None
    thought: str | None
    depth: int
    score: float = 0.0
    rationale: str = ""
    status: NodeStatus = NodeStatus.PENDING
    children: list[str] = field(default_factory=list)


@dataclass(frozen=True, slots=True)
class SearchResult(Generic[StateT]):
    solution: SearchNode[StateT] | None
    nodes: tuple[SearchNode[StateT], ...]
    expanded_nodes: int
    generated_nodes: int
    stop_reason: str

    @property
    def solved(self) -> bool:
        return self.solution is not None


class ThoughtGenerator(Protocol[ProblemT, StateT]):
    def generate(self, state: StateT, problem: ProblemT) -> Iterable[Candidate[StateT]]: ...


class StateEvaluator(Protocol[ProblemT, StateT]):
    def evaluate(self, state: StateT, problem: ProblemT) -> Evaluation: ...


class SolutionValidator(Protocol[ProblemT, StateT]):
    def validate(self, state: StateT, problem: ProblemT) -> ValidationResult: ...
