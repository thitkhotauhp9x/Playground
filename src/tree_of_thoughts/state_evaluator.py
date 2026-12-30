"""Candidate evaluation interface."""
from typing import Protocol, Sequence, TypeVar

from .evaluation import BaseEvaluation
from .state import HashableState

StateT = TypeVar("StateT", bound=HashableState)
ProblemT = TypeVar("ProblemT")


class StateEvaluator(Protocol[StateT, ProblemT]):
    def evaluate(
        self, states: Sequence[StateT], problem: ProblemT
    ) -> Sequence[BaseEvaluation]: ...
