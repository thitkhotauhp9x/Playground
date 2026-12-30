"""Shared state protocol for search implementations."""
from typing import Protocol


class HashableState(Protocol):
    """A state with stable equality and hashing semantics."""

    def __hash__(self) -> int: ...

    def __eq__(self, other: object, /) -> bool: ...
