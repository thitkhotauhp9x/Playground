"""Candidate generation interface."""
from typing import Protocol, TypeVar

from .base_candidate import BaseCandidate

StateT = TypeVar("StateT")
ProblemT = TypeVar("ProblemT")


class CandidateGenerator(Protocol[StateT, ProblemT]):
    def generate(
        self, state: StateT, problem: ProblemT
    ) -> list[BaseCandidate[StateT]]: ...
