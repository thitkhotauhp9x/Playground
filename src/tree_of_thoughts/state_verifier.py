"""Candidate verification interface."""
from typing import Protocol, TypeVar

StateT = TypeVar("StateT")
ProblemT = TypeVar("ProblemT")


class StateVerifier(Protocol[StateT, ProblemT]):
    def verify(self, state: StateT, problem: ProblemT) -> bool | None: ...
