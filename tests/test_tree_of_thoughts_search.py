from dataclasses import dataclass

from tree_of_thoughts.models import Candidate, Evaluation, ValidationResult
from tree_of_thoughts.search import DepthFirstSearch


@dataclass(frozen=True)
class ToyState:
    path: tuple[str, ...]


class ToyGenerator:
    def generate(self, state, problem):
        del problem
        if len(state.path) >= 2:
            return []
        return [Candidate(ToyState(state.path + (choice,)), choice) for choice in ("bad", "good")]


class ToyEvaluator:
    def evaluate(self, state, problem):
        del problem
        return Evaluation(1.0 if state.path and state.path[-1] == "good" else 0.0)


class ToyValidator:
    def validate(self, state, problem):
        del problem
        return ValidationResult(state.path[-1:] == ("good",), "not the goal")


def test_dfs_orders_children_by_evaluator_and_uses_validator():
    search = DepthFirstSearch(
        generator=ToyGenerator(),
        evaluator=ToyEvaluator(),
        validator=ToyValidator(),
        is_terminal=lambda state: len(state.path) == 1,
        state_key=lambda state: "/".join(state.path),
    )
    result = search.solve(problem=None, initial_state=ToyState(()))
    assert result.solved
    assert result.solution is not None
    assert result.solution.state.path == ("good",)


def test_node_budget_is_reported():
    search = DepthFirstSearch(
        generator=ToyGenerator(),
        evaluator=ToyEvaluator(),
        validator=ToyValidator(),
        is_terminal=lambda state: len(state.path) == 1,
        state_key=lambda state: "/".join(state.path),
        max_nodes=1,
    )
    result = search.solve(problem=None, initial_state=ToyState(()))
    assert result.generated_nodes == 1
    assert result.stop_reason == "max_nodes"
