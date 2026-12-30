"""Candidate generation interface."""
from typing import Any, Protocol, TypeVar

from .base_candidate import BaseCandidate

StateT = TypeVar("StateT")


class CandidateGenerator(Protocol[StateT]):
    def generate(
        self, state: StateT, problem: Any
    ) -> list[BaseCandidate[StateT]]: ...
