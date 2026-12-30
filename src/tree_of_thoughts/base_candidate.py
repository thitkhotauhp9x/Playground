"""Base candidate representation used by search strategies."""
from dataclasses import dataclass
from typing import Generic, TypeVar

from .state import HashableState

StateT = TypeVar("StateT", bound=HashableState)


@dataclass(frozen=True, slots=True)
class BaseCandidate(Generic[StateT]):
    """A candidate wraps the state proposed for further evaluation."""

    state: StateT
