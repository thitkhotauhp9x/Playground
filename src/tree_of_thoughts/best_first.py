"""Global Best-First Search for Tree of Thoughts.

The evaluator ranks pending states; only the verifier decides whether a
candidate is a solution. Failed candidates remain in the graph for inspection.
"""
from __future__ import annotations

import heapq
import itertools
import math
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Generic, Protocol, Sequence, TypeVar


StateT = TypeVar("StateT")
EvaluationT = TypeVar("EvaluationT")


class Evaluation(Protocol):
    score: float


class _NodeView:
    def __init__(self, graph: "_DirectedGraph") -> None:
        self._graph = graph

    def __getitem__(self, node_id: str) -> dict[str, Any]:
        return self._graph._nodes[node_id]

    def __call__(self, data: bool = False) -> list[Any]:
        if data:
            return list(self._graph._nodes.items())
        return list(self._graph._nodes)


class _DirectedGraph:
    """Small directed-graph surface used by the reasoning graph."""

    def __init__(self) -> None:
        self._nodes: dict[str, dict[str, Any]] = {}
        self._children: dict[str, list[str]] = {}
        self._parents: dict[str, list[str]] = {}
        self.nodes = _NodeView(self)

    def add_node(self, node_id: str, **attrs: Any) -> None:
        self._nodes.setdefault(node_id, {}).update(attrs)
        self._children.setdefault(node_id, [])
        self._parents.setdefault(node_id, [])

    def add_edge(self, parent: str, child: str) -> None:
        self._children[parent].append(child)
        self._parents[child].append(parent)

    def successors(self, node_id: str) -> list[str]:
        return list(self._children[node_id])

    def predecessors(self, node_id: str) -> list[str]:
        return list(self._parents[node_id])

    def number_of_nodes(self) -> int:
        return len(self._nodes)

    def __contains__(self, node_id: object) -> bool:
        return node_id in self._nodes


class NodeStatus(str, Enum):
    PENDING = "pending"
    RUNNING = "running"
    EXPANDED = "expanded"
    FAILED = "failed"
    SUCCEEDED = "succeeded"
    DEAD_END = "dead_end"
    EXHAUSTED = "exhausted"
    LIMIT_REACHED = "limit_reached"


class CandidateGenerator(Protocol[StateT]):
    def generate(self, state: StateT, problem: Any) -> list[Any]: ...


class StateEvaluator(Protocol[StateT]):
    def evaluate(\n        self, states: Sequence[StateT], problem: Any\n    ) -> Sequence[Evaluation]: ...


class StateVerifier(Protocol[StateT]):
    def verify(self, state: StateT, problem: Any) -> bool | None: ...


@dataclass(frozen=True, slots=True)
class SearchLimits:
    max_expansions: int = 100
    max_nodes: int = 1000
    max_depth: int = 20

    def __post_init__(self) -> None:
        if self.max_expansions < 0 or self.max_nodes < 1 or self.max_depth < 0:
            raise ValueError("Search limits must be non-negative (max_nodes >= 1).")


@dataclass(frozen=True, slots=True)
class SearchResult(Generic[StateT]):
    solution: StateT | None
    graph: _DirectedGraph
    success: bool
    solution_node: str | None
    expansions: int
    reason: str


@dataclass(order=True, frozen=True, slots=True)
class _QueueEntry:
    priority: float
    sequence: int
    node_id: str = field(compare=False)


class PriorityQueue:
    """Max-priority queue; ties are resolved FIFO."""

    def __init__(self) -> None:
        self._heap: list[_QueueEntry] = []
        self._sequence = itertools.count()

    def push(self, node_id: str, score: float) -> None:
        if not math.isfinite(score):
            raise ValueError(f"Score must be finite, got {score!r}.")
        heapq.heappush(
            self._heap,
            _QueueEntry(priority=-score, sequence=next(self._sequence), node_id=node_id),
        )

    def pop_best(self) -> str:
        if not self._heap:
            raise IndexError("PriorityQueue is empty.")
        return heapq.heappop(self._heap).node_id

    def is_empty(self) -> bool:
        return not self._heap

    def __len__(self) -> int:
        return len(self._heap)


class ReasoningGraph:
    """Stores all explored and pending states, including failed alternatives."""

    def __init__(self) -> None:
        self.graph = _DirectedGraph()

    def add_root(self, state: Any) -> None:
        self.graph.add_node(
            "root", state=state, score=0.0, depth=0,
            status=NodeStatus.PENDING.value, label="Root",
        )

    def add_child(
        self, node_id: str, parent_id: str, state: Any, score: float, depth: int
    ) -> None:
        self.graph.add_node(
            node_id, state=state, score=score, depth=depth,
            status=NodeStatus.PENDING.value, label=str(state)[:80],
        )
        self.graph.add_edge(parent_id, node_id)

    def set_status(self, node_id: str, status: NodeStatus) -> None:
        self.graph.nodes[node_id]["status"] = status.value

    def get_reasoning_path(self, node_id: str) -> list[Any]:
        if node_id not in self.graph:
            raise KeyError(f"Unknown node: {node_id}")
        path: list[Any] = []
        current = node_id
        while current != "root":
            path.append(self.graph.nodes[current]["state"])
            parents = list(self.graph.predecessors(current))
            if len(parents) != 1:
                raise ValueError(f"Expected exactly one parent for {current!r}.")
            current = parents[0]
        return list(reversed(path))


class GlobalBestFirstSearch(Generic[StateT]):
    """Expand the globally highest-scoring pending state until verified or exhausted."""

    def __init__(
        self,
        generator: CandidateGenerator[StateT],
        evaluator: StateEvaluator[StateT],
        verifier: StateVerifier[StateT],
        limits: SearchLimits | None = None,
        state_key: Any | None = None,
    ) -> None:
        self.generator = generator
        self.evaluator = evaluator
        self.verifier = verifier
        self.limits = limits or SearchLimits()
        self.state_key = state_key or (lambda state: repr(state))
        self.reasoning = ReasoningGraph()

    @staticmethod
    def _score(evaluation: Any) -> float:
        raw_score = getattr(evaluation, "score", evaluation)
        try:
            score = float(raw_score)
        except (TypeError, ValueError) as error:
            raise ValueError(f"Evaluator returned a non-numeric score: {raw_score!r}") from error
        if not math.isfinite(score):
            raise ValueError(f"Evaluator returned a non-finite score: {score!r}")
        return score

    def search(self, initial_state: StateT, problem: Any) -> SearchResult[StateT]:
        self.reasoning = ReasoningGraph()
        graph = self.reasoning.graph
        frontier = PriorityQueue()
        counter = itertools.count(1)
        self.reasoning.add_root(initial_state)
        frontier.push("root", 0.0)

        # Keep state identity separate from node identity: repeated states reached
        # by different paths are preserved in the graph but expanded only once.
        scheduled_states = {self.state_key(initial_state)}
        expansions = 0

        while not frontier.is_empty():
            node_id = frontier.pop_best()
            node = graph.nodes[node_id]
            state = node["state"]
            depth = node["depth"]
            self.reasoning.set_status(node_id, NodeStatus.RUNNING)

            verification = self.verifier.verify(state, problem)
            if verification is True:
                self.reasoning.set_status(node_id, NodeStatus.SUCCEEDED)
                return SearchResult(state, graph, True, node_id, expansions, "solution_found")
            if verification is False:
                self.reasoning.set_status(node_id, NodeStatus.FAILED)
                self._refresh_ancestors(node_id)
                continue

            if depth >= self.limits.max_depth:
                self.reasoning.set_status(node_id, NodeStatus.EXHAUSTED)
                self._refresh_ancestors(node_id)
                continue

            if expansions >= self.limits.max_expansions:
                self.reasoning.set_status(node_id, NodeStatus.LIMIT_REACHED)
                self._mark_pending_limit(frontier)
                return SearchResult(None, graph, False, None, expansions, "max_expansions")

            if graph.number_of_nodes() >= self.limits.max_nodes:
                self.reasoning.set_status(node_id, NodeStatus.LIMIT_REACHED)
                self._mark_pending_limit(frontier)
                return SearchResult(None, graph, False, None, expansions, "max_nodes")

            candidates = self.generator.generate(state, problem)
            expansions += 1
            if not candidates:
                self.reasoning.set_status(node_id, NodeStatus.DEAD_END)
                self._refresh_ancestors(node_id)
                continue

            states = [getattr(candidate, "state", candidate) for candidate in candidates]
            unique: list[StateT] = []
            local_seen: set[Any] = set()
            for child_state in states:
                key = self.state_key(child_state)
                if key not in local_seen:
                    local_seen.add(key)
                    unique.append(child_state)

            if not unique:
                self.reasoning.set_status(node_id, NodeStatus.DEAD_END)
                self._refresh_ancestors(node_id)
                continue

            remaining = self.limits.max_nodes - graph.number_of_nodes()
            truncated_by_node_limit = len(unique) > remaining
            if remaining <= 0:
                self.reasoning.set_status(node_id, NodeStatus.LIMIT_REACHED)
                self._mark_pending_limit(frontier)
                return SearchResult(None, graph, False, None, expansions, "max_nodes")
            if truncated_by_node_limit:
                unique = unique[:remaining]

            evaluations = self.evaluator.evaluate(unique, problem)
            if len(evaluations) != len(unique):
                raise ValueError(
                    "Evaluator must return exactly one evaluation per candidate "
                    f"({len(evaluations)} != {len(unique)})."
                )

            for child_state, evaluation in zip(unique, evaluations):
                score = self._score(evaluation)
                child_id = f"n{next(counter)}"
                child_depth = depth + 1
                self.reasoning.add_child(
                    child_id, node_id, child_state, score, child_depth
                )
                key = self.state_key(child_state)
                if key not in scheduled_states:
                    scheduled_states.add(key)
                    frontier.push(child_id, score)
                else:
                    # Duplicate states are retained for provenance but are not
                    # needlessly evaluated again through another path.
                    self.reasoning.set_status(child_id, NodeStatus.EXHAUSTED)

            self.reasoning.set_status(node_id, NodeStatus.EXPANDED)
            self._refresh_ancestors(node_id)

            if truncated_by_node_limit:
                self._mark_pending_limit(frontier)
                return SearchResult(None, graph, False, None, expansions, "max_nodes")
            if graph.number_of_nodes() >= self.limits.max_nodes and not frontier.is_empty():
                self._mark_pending_limit(frontier)
                return SearchResult(None, graph, False, None, expansions, "max_nodes")

        return SearchResult(None, graph, False, None, expansions, "frontier_exhausted")

    def _refresh_ancestors(self, node_id: str) -> None:
        graph = self.reasoning.graph
        terminal = {
            NodeStatus.FAILED.value,
            NodeStatus.DEAD_END.value,
            NodeStatus.EXHAUSTED.value,
        }
        current = node_id
        while current != "root":
            parents = list(graph.predecessors(current))
            if not parents:
                return
            parent = parents[0]
            parent_status = graph.nodes[parent]["status"]
            children = list(graph.successors(parent))
            if children and all(graph.nodes[child]["status"] in terminal for child in children):
                if parent_status == NodeStatus.EXPANDED.value:
                    self.reasoning.set_status(parent, NodeStatus.EXHAUSTED)
                    current = parent
                    continue
            return

    def _mark_pending_limit(self, frontier: PriorityQueue) -> None:
        graph = self.reasoning.graph
        while not frontier.is_empty():
            node_id = frontier.pop_best()
            if graph.nodes[node_id]["status"] == NodeStatus.PENDING.value:
                self.reasoning.set_status(node_id, NodeStatus.LIMIT_REACHED)
