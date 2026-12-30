"""Candidate verification interface."""
from typing import Any, Protocol, TypeVar

StateT = TypeVar("StateT")

class StateVerifier(Protocol[StateT]):
    def verify(self, state: StateT, problem: Any) -> bool | None: ...
