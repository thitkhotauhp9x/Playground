"""Candidate generation interface."""
from typing import Any, Protocol, TypeVar

StateT = TypeVar("StateT")

class CandidateGenerator(Protocol[StateT]):
    def generate(self, state: StateT, problem: Any) -> list[Any]: ...
