"""Candidate generation interface."""
from typing import Protocol, TypeVar

from .base_candidate import BaseCandidate
from .state import HashableState

StateT = TypeVar("StateT", bound=HashableState)
ProblemT = TypeVar("ProblemT")


class CandidateGenerator(Protocol[StateT, ProblemT]):
    def generate(
        self, state: StateT, problem: ProblemT
    ) -> set[BaseCandidate[StateT]]: ...
