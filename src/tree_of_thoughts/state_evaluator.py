"""Candidate evaluation interface."""
from typing import Any, Protocol, Sequence, TypeVar

from .evaluation import BaseEvaluation

StateT = TypeVar("StateT")


class StateEvaluator(Protocol[StateT]):
    def evaluate(
        self, states: Sequence[StateT], problem: Any
    ) -> Sequence[BaseEvaluation]: ...
