"""Global best-first search orchestration."""
from __future__ import annotations

import itertools
import math
from collections.abc import Sequence
from typing import Generic, TypeVar

from .base_candidate import BaseCandidate
from .candidate_generator import CandidateGenerator
from .evaluation import BaseEvaluation
from .node_status import NodeStatus
from .priority_queue import PriorityQueue
from .reasoning_graph import ReasoningGraph
from .search_limits import SearchLimits
from .search_result import SearchResult
from .state_evaluator import StateEvaluator
from .state_verifier import StateVerifier
from .state import HashableState

StateT = TypeVar("StateT", bound=HashableState)
ProblemT = TypeVar("ProblemT")


class GlobalBestFirstSearch(Generic[StateT, ProblemT]):
    """Expand the globally highest-scoring pending state until verified or exhausted."""

    def __init__(
        self,
        generator: CandidateGenerator[StateT, ProblemT],
        evaluator: StateEvaluator[StateT, ProblemT],
        verifier: StateVerifier[StateT, ProblemT],
        limits: SearchLimits | None = None,
    ) -> None:
        self.generator = generator
        self.evaluator = evaluator
        self.verifier = verifier
        self.limits = limits or SearchLimits()
        self.reasoning: ReasoningGraph[StateT] = ReasoningGraph()

    @staticmethod
    def _score(evaluation: BaseEvaluation) -> float:
        score = evaluation.score
        if not math.isfinite(score):
            raise ValueError(f"Evaluator returned a non-finite score: {score!r}")
        return score

    def search(self, initial_state: StateT, problem: ProblemT) -> SearchResult[StateT]:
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
        self._expansions = 0

    def _process_node(
        self, node_id: str, problem: ProblemT
    ) -> SearchResult[StateT] | None:
        """Verify a queued node, then expand it when it remains eligible.

        A True verification returns a successful result; False rejects the
        node; None means verification is inconclusive and search may continue.
        Depth and global limits are checked before candidate expansion.
        """
        self.reasoning.set_status(node_id, NodeStatus.RUNNING)

        verification = self._verify_node(node_id, problem)
        if verification is True:
            solution = self.reasoning.get_node(node_id)
            return self._build_result("solution_found", solution, node_id)

        if verification is False:
            return None

        # verification is None: continue processing the node.
        if self._exhaust_node_at_max_depth(node_id):
            return None

        result = self._stop_if_limited(node_id)
        if result is not None:
            return result

        return self._expand_node(node_id, problem)

    def _verify_node(
        self, node_id: str, problem: ProblemT
    ) -> bool | None:
        state = self.reasoning.get_node(node_id)
        verification = self.verifier.verify(state, problem)
        if verification is True:
            self.reasoning.set_status(node_id, NodeStatus.SUCCEEDED)
        elif verification is False:
            self.reasoning.set_status(node_id, NodeStatus.FAILED)
            self._refresh_ancestors(node_id)
        return verification

    def _exhaust_node_at_max_depth(self, node_id: str) -> bool:
        depth = self.reasoning.get_depth(node_id)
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
        self, node_id: str, problem: ProblemT
    ) -> SearchResult[StateT] | None:
        state = self.reasoning.get_node(node_id)
        depth = self.reasoning.get_depth(node_id)
        self._expansions += 1
        candidates = self.generator.generate(state, problem)
        candidates = self._filter_path_cycles(node_id, candidates)
        if not candidates:
            self._mark_dead_end(node_id)
            return None

        remaining = self._remaining_node_capacity()
        if remaining <= 0:
            return self._stop_at_node_limit(node_id)

        states = [candidate.state for candidate in candidates]
        evaluations = self._evaluate_candidates(states, problem)
        ranked = sorted(
            zip(states, evaluations),
            key=lambda item: self._score(item[1]),
            reverse=True,
        )
        truncated = len(ranked) > remaining
        selected = ranked[:remaining]
        selected_states = [state for state, _ in selected]
        selected_evaluations = [evaluation for _, evaluation in selected]
        self._schedule_candidates(
            node_id, selected_states, selected_evaluations, depth + 1
        )
        self._complete_expansion(node_id)

        if truncated or self._node_limit_blocks_pending_nodes():
            self._mark_pending_limit()
            return self._build_result("max_nodes")

        return None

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
        self, states: Sequence[StateT], problem: ProblemT
    ) -> Sequence[BaseEvaluation]:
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

    def _schedule_candidates(
        self,
        parent_id: str,
        states: Sequence[StateT],
        evaluations: Sequence[BaseEvaluation],
        depth: int,
    ) -> None:
        for state, evaluation in zip(states, evaluations):
            score = self._score(evaluation)
            node_id = f"n{next(self._node_ids)}"
            self.reasoning.add_child(
                node_id, parent_id, state, score, depth
            )
            self._frontier.push(node_id, score)

    def _filter_path_cycles(
        self, parent_id: str, candidates: set[BaseCandidate[StateT]]
    ) -> set[BaseCandidate[StateT]]:
        path_states = self._path_states(parent_id)
        return {
            candidate
            for candidate in candidates
            if candidate.state not in path_states
        }

    def _path_states(self, node_id: str) -> set[StateT]:
        path_states: set[StateT] = set()
        current: str | None = node_id

        while current is not None:
            state = self.reasoning.graph.nodes[current]["state"]
            path_states.add(state)
            current = self._parent_node_id(current)

        return path_states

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
        children = list(graph.successors(node_id))
        return bool(children) and all(
            graph.nodes[child]["status"] in terminal_statuses
            for child in children
        )

    def _mark_pending_limit(self) -> None:
        graph = self.reasoning.graph
        while not self._frontier.is_empty():
            node_id = self._frontier.pop_best()
            if graph.nodes[node_id]["status"] == NodeStatus.PENDING.value:
                self.reasoning.set_status(node_id, NodeStatus.LIMIT_REACHED)
