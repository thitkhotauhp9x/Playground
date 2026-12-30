"""Result returned by a best-first search."""
from dataclasses import dataclass
from typing import Generic, TypeVar
import networkx as nx

StateT = TypeVar("StateT")

@dataclass(frozen=True, slots=True)
class SearchResult(Generic[StateT]):
    solution: StateT | None
    graph: nx.DiGraph
    success: bool
    solution_node: str | None
    expansions: int
    reason: str
