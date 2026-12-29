from __future__ import annotations

from collections.abc import Callable
from typing import Generic, TypeVar

from tree_of_thoughts.models import (
    NodeStatus,
    SearchNode,
    SearchResult,
    SolutionValidator,
    StateEvaluator,
    ThoughtGenerator,
)

ProblemT = TypeVar("ProblemT")
StateT = TypeVar("StateT")


class DepthFirstSearch(Generic[ProblemT, StateT]):
    """Iterative DFS; evaluator orders siblings, validator decides correctness."""

    def __init__(
        self,
        *,
        generator: ThoughtGenerator[ProblemT, StateT],
        evaluator: StateEvaluator[ProblemT, StateT],
        validator: SolutionValidator[ProblemT, StateT],
        is_terminal: Callable[[StateT], bool],
        state_key: Callable[[StateT], str],
        max_nodes: int = 100_000,
        max_depth: int = 20,
    ) -> None:
        if max_nodes < 1:
            raise ValueError("max_nodes must be at least 1")
        if max_depth < 0:
            raise ValueError("max_depth cannot be negative")
        self.generator = generator
        self.evaluator = evaluator
        self.validator = validator
        self.is_terminal = is_terminal
        self.state_key = state_key
        self.max_nodes = max_nodes
        self.max_depth = max_depth

    def solve(self, problem: ProblemT, initial_state: StateT) -> SearchResult[StateT]:
        evaluation = self.evaluator.evaluate(initial_state, problem)
        root = SearchNode(
            node_id="n0",
            state=initial_state,
            parent_id=None,
            thought=None,
            depth=0,
            score=evaluation.score,
            rationale=evaluation.rationale,
        )
        nodes: dict[str, SearchNode[StateT]] = {root.node_id: root}
        seen = {self.state_key(initial_state)}
        stack = [root.node_id]
        expanded = 0
        generated = 1
        solution: SearchNode[StateT] | None = None
        budget_exhausted = False

        while stack:
            node = nodes[stack.pop()]
            if self.is_terminal(node.state):
                validation = self.validator.validate(node.state, problem)
                if validation.valid:
                    node.status = NodeStatus.SOLUTION
                    solution = node
                    break
                node.status = NodeStatus.DEAD_END
                node.rationale = validation.reason or node.rationale
                continue
            if node.depth >= self.max_depth:
                node.status = NodeStatus.DEAD_END
                continue
            if generated >= self.max_nodes:
                budget_exhausted = True
                continue

            candidates = list(self.generator.generate(node.state, problem))
            ranked: list[tuple[float, int, SearchNode[StateT]]] = []
            for index, candidate in enumerate(candidates):
                key = self.state_key(candidate.state)
                if key in seen:
                    continue
                seen.add(key)
                child_eval = self.evaluator.evaluate(candidate.state, problem)
                child = SearchNode(
                    node_id=f"n{generated}",
                    state=candidate.state,
                    parent_id=node.node_id,
                    thought=candidate.thought,
                    depth=node.depth + 1,
                    score=child_eval.score,
                    rationale=child_eval.rationale,
                )
                nodes[child.node_id] = child
                node.children.append(child.node_id)
                generated += 1
                ranked.append((child.score, -index, child))
                if generated >= self.max_nodes:
                    if index < len(candidates) - 1:
                        budget_exhausted = True
                    break

            node.status = NodeStatus.EXPANDED if ranked else NodeStatus.DEAD_END
            expanded += 1
            # Stack is LIFO: push low scores first, so the highest score is popped first.
            ranked.sort(key=lambda item: (item[0], item[1]))
            stack.extend(child.node_id for _, _, child in ranked)

        reason = "solution_found" if solution else (
            "max_nodes" if budget_exhausted else "frontier_exhausted"
        )
        return SearchResult(solution, tuple(nodes.values()), expanded, generated, reason)
