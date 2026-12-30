"""Candidate verification interface."""
from typing import Protocol, TypeVar

from .state import HashableState

StateT = TypeVar("StateT", bound=HashableState)
ProblemT = TypeVar("ProblemT")


class StateVerifier(Protocol[StateT, ProblemT]):
    def verify(self, state: StateT, problem: ProblemT) -> bool | None: ...
