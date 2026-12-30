"""Global Best-First Search for Tree of Thoughts.

The evaluator ranks pending states; only the verifier decides whether a
candidate is a solution. Failed candidates remain in the graph for inspection.
"""
from __future__ import annotations

import heapq
import itertools
import math

import networkx as nx
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Generic, Protocol, Sequence, TypeVar


StateT = TypeVar("StateT")
EvaluationT = TypeVar("EvaluationT")


class Evaluation(Protocol):
    score: float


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
    def evaluate(
        self, states: Sequence[StateT], problem: Any
    ) -> Sequence[Evaluation]: ...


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
    graph: nx.DiGraph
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
        self.graph = nx.DiGraph()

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
        self._initialize_search(initial_state)

        while not self._frontier.is_empty():
            node_id = self._frontier.pop_best()
            result = self._process_node(node_id, problem)
            if result is not None:
                return result

        return self._build_result("frontier_exhausted")

    def _initialize_search(self, initial_state: StateT) -> None:
        self.reasoning = ReasoningGraph()
        self.reasoning.add_root(initial_state)
        self._frontier = PriorityQueue()
        self._frontier.push("root", 0.0)
        self._node_ids = itertools.count(1)
        self._scheduled_states = {self.state_key(initial_state)}
        self._expansions = 0

    def _process_node(
        self, node_id: str, problem: Any
    ) -> SearchResult[StateT] | None:
        """Verify a queued node, then expand it when it remains eligible.

        A True verification returns a successful result; False rejects the
        node; None means verification is inconclusive and search may continue.
        Depth and global limits are checked before candidate expansion.
        """
        node = self.reasoning.graph.nodes[node_id]
        state = node["state"]
        depth = node["depth"]
        self.reasoning.set_status(node_id, NodeStatus.RUNNING)

        verification = self._verify_node(node_id, state, problem)
        if verification is not None:
            if verification:
                return self._build_result("solution_found", state, node_id)
            return None

        if self._exhaust_node_at_max_depth(node_id, depth):
            return None

        result = self._stop_if_limited(node_id)
        if result is not None:
            return result

        return self._expand_node(node_id, state, depth, problem)

    def _verify_node(
        self, node_id: str, state: StateT, problem: Any
    ) -> bool | None:
        verification = self.verifier.verify(state, problem)
        if verification is True:
            self.reasoning.set_status(node_id, NodeStatus.SUCCEEDED)
        elif verification is False:
            self.reasoning.set_status(node_id, NodeStatus.FAILED)
            self._refresh_ancestors(node_id)
        return verification

    def _exhaust_node_at_max_depth(self, node_id: str, depth: int) -> bool:
        if depth < self.limits.max_depth:
            return False

        self.reasoning.set_status(node_id, NodeStatus.EXHAUSTED)
        self._refresh_ancestors(node_id)
        return True

    def _stop_if_limited(
        self, node_id: str
    ) -> SearchResult[StateT] | None:
        reason = self._limit_reason()
        if reason is None:
            return None

        self.reasoning.set_status(node_id, NodeStatus.LIMIT_REACHED)
        self._mark_pending_limit()
        return self._build_result(reason)

    def _limit_reason(self) -> str | None:
        if self._expansions >= self.limits.max_expansions:
            return "max_expansions"
        if self.reasoning.graph.number_of_nodes() >= self.limits.max_nodes:
            return "max_nodes"
        return None

    def _expand_node(
        self, node_id: str, state: StateT, depth: int, problem: Any
    ) -> SearchResult[StateT] | None:
        candidates = self._generate_candidates(state, problem)
        states = self._unique_candidate_states(candidates)
        if not states:
            self._mark_dead_end(node_id)
            return None

        remaining = self._remaining_node_capacity()
        if remaining <= 0:
            return self._stop_at_node_limit(node_id)

        truncated = len(states) > remaining
        states = states[:remaining]
        evaluations = self._evaluate_candidates(states, problem)
        self._schedule_candidates(node_id, states, evaluations, depth + 1)
        self._complete_expansion(node_id)

        if truncated or self._node_limit_blocks_pending_nodes():
            self._mark_pending_limit()
            return self._build_result("max_nodes")

        return None

    def _generate_candidates(self, state: StateT, problem: Any) -> list[Any]:
        candidates = self.generator.generate(state, problem)
        self._expansions += 1
        return candidates

    def _mark_dead_end(self, node_id: str) -> None:
        self.reasoning.set_status(node_id, NodeStatus.DEAD_END)
        self._refresh_ancestors(node_id)

    def _remaining_node_capacity(self) -> int:
        return self.limits.max_nodes - self.reasoning.graph.number_of_nodes()

    def _stop_at_node_limit(self, node_id: str) -> SearchResult[StateT]:
        self.reasoning.set_status(node_id, NodeStatus.LIMIT_REACHED)
        self._mark_pending_limit()
        return self._build_result("max_nodes")

    def _evaluate_candidates(
        self, states: Sequence[StateT], problem: Any
    ) -> Sequence[Evaluation]:
        evaluations = self.evaluator.evaluate(states, problem)
        if len(evaluations) != len(states):
            raise ValueError(
                "Evaluator must return exactly one evaluation per candidate "
                f"({len(evaluations)} != {len(states)})."
            )
        return evaluations

    def _complete_expansion(self, node_id: str) -> None:
        self.reasoning.set_status(node_id, NodeStatus.EXPANDED)
        self._refresh_ancestors(node_id)

    def _node_limit_blocks_pending_nodes(self) -> bool:
        return (
            self.reasoning.graph.number_of_nodes() >= self.limits.max_nodes
            and not self._frontier.is_empty()
        )

    def _unique_candidate_states(self, candidates: Sequence[Any]) -> list[StateT]:
        unique: list[StateT] = []
        seen: set[Any] = set()
        for candidate in candidates:
            state = getattr(candidate, "state", candidate)
            key = self.state_key(state)
            if key not in seen:
                seen.add(key)
                unique.append(state)
        return unique

    def _schedule_candidates(
        self,
        parent_id: str,
        states: Sequence[StateT],
        evaluations: Sequence[Evaluation],
        depth: int,
    ) -> None:
        for state, evaluation in zip(states, evaluations):
            score = self._score(evaluation)
            node_id = f"n{next(self._node_ids)}"
            self.reasoning.add_child(
                node_id, parent_id, state, score, depth
            )

            key = self.state_key(state)
            if key in self._scheduled_states:
                self.reasoning.set_status(node_id, NodeStatus.EXHAUSTED)
                continue

            self._scheduled_states.add(key)
            self._frontier.push(node_id, score)

    def _build_result(
        self,
        reason: str,
        solution: StateT | None = None,
        solution_node: str | None = None,
    ) -> SearchResult[StateT]:
        return SearchResult(
            solution=solution,
            graph=self.reasoning.graph,
            success=solution_node is not None,
            solution_node=solution_node,
            expansions=self._expansions,
            reason=reason,
        )

    def _refresh_ancestors(self, node_id: str) -> None:
        current = node_id
        while (parent_id := self._parent_node_id(current)) is not None:
            if not self._can_exhaust_parent(parent_id):
                return

            self.reasoning.set_status(parent_id, NodeStatus.EXHAUSTED)
            current = parent_id

    def _parent_node_id(self, node_id: str) -> str | None:
        return next(iter(self.reasoning.graph.predecessors(node_id)), None)

    def _can_exhaust_parent(self, node_id: str) -> bool:
        graph = self.reasoning.graph
        return (
            graph.nodes[node_id]["status"] == NodeStatus.EXPANDED.value
            and self._all_children_terminal(node_id)
        )

    def _all_children_terminal(self, node_id: str) -> bool:
        graph = self.reasoning.graph
        terminal_statuses = {
            NodeStatus.FAILED.value,
            NodeStatus.DEAD_END.value,
            NodeStatus.EXHAUSTED.value,
        }
        children = graph.successors(node_id)
        return any(graph.successors(node_id)) and all(
            graph.nodes[child]["status"] in terminal_statuses
            for child in children
        )

    def _mark_pending_limit(self) -> None:
        graph = self.reasoning.graph
        while not self._frontier.is_empty():
            node_id = self._frontier.pop_best()
            if graph.nodes[node_id]["status"] == NodeStatus.PENDING.value:
                self.reasoning.set_status(node_id, NodeStatus.LIMIT_REACHED)
