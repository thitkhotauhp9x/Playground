"""Graph storage and status operations for explored states."""
from typing import Generic, TypeVar

import networkx as nx

from .node_status import NodeStatus
from .state import HashableState

StateT = TypeVar("StateT", bound=HashableState)


class ReasoningGraph(Generic[StateT]):
    """Stores all explored and pending states, including failed alternatives."""

    def __init__(self) -> None:
        self.graph = nx.DiGraph()

    def add_root(self, state: StateT) -> None:
        self.graph.add_node(
            "root", state=state, score=0.0, depth=0,
            status=NodeStatus.PENDING.value, label="Root",
        )

    def add_child(
        self, node_id: str, parent_id: str, state: StateT, score: float, depth: int
    ) -> None:
        self.graph.add_node(
            node_id, state=state, score=score, depth=depth,
            status=NodeStatus.PENDING.value, label=str(state)[:80],
        )
        self.graph.add_edge(parent_id, node_id)

    def get_node(self, node_id: str) -> StateT:
        """Return the state stored in a reasoning node."""
        if node_id not in self.graph:
            raise KeyError(f"Unknown node: {node_id}")
        return self.graph.nodes[node_id]["state"]

    def get_depth(self, node_id: str) -> int:
        """Return the depth of a reasoning node."""
        if node_id not in self.graph:
            raise KeyError(f"Unknown node: {node_id}")
        return self.graph.nodes[node_id]["depth"]

    def set_status(self, node_id: str, status: NodeStatus) -> None:
        self.graph.nodes[node_id]["status"] = status.value

    def get_reasoning_path(self, node_id: str) -> list[StateT]:
        if node_id not in self.graph:
            raise KeyError(f"Unknown node: {node_id}")
        path: list[StateT] = []
        current = node_id
        while current != "root":
            path.append(self.graph.nodes[current]["state"])
            parents = list(self.graph.predecessors(current))
            if len(parents) != 1:
                raise ValueError(f"Expected exactly one parent for {current!r}.")
            current = parents[0]
        return list(reversed(path))
