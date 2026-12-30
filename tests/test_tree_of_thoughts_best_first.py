from dataclasses import dataclass

import pytest

from tree_of_thoughts.base_candidate import BaseCandidate
from tree_of_thoughts.evaluation import BaseEvaluation
from tree_of_thoughts.best_first import (
    GlobalBestFirstSearch,
    NodeStatus,
    PriorityQueue,
    SearchLimits,
)


class MappingGenerator:
    def __init__(self, children):
        self.children = children

    def generate(self, state, problem):
        return [BaseCandidate(child) for child in self.children.get(state, [])]


class MappingEvaluator:
    def __init__(self, scores):
        self.scores = scores

    def evaluate(self, states, problem):
        return [BaseEvaluation(self.scores[state]) for state in states]


class SetVerifier:
    def __init__(self, answers=None, failures=None):
        self.answers = set(answers or [])
        self.failures = set(failures or [])

    def verify(self, state, problem):
        if state in self.answers:
            return True
        if state in self.failures:
            return False
        return None


def make_search(children, scores, answers=None, failures=None, **limits):
    return GlobalBestFirstSearch(
        generator=MappingGenerator(children),
        evaluator=MappingEvaluator(scores),
        verifier=SetVerifier(answers, failures),
        limits=SearchLimits(**limits),
    )


def test_priority_queue_selects_highest_score_and_fifo_ties():
    queue = PriorityQueue()
    queue.push("low", 0.1)
    queue.push("first", 0.9)
    queue.push("second", 0.9)
    assert queue.pop_best() == "first"
    assert queue.pop_best() == "second"
    assert queue.pop_best() == "low"


def test_global_best_first_can_switch_between_branches():
    search = make_search(
        {"root": ["A", "B"], "A": ["A1"], "B": ["B1"]},
        {"A": 0.9, "B": 0.8, "A1": 0.1, "B1": 0.85},
        answers={"B1"},
    )
    result = search.search("root", None)
    assert result.success
    assert result.solution == "B1"
    # B1 is generated after B is expanded; its higher score is popped globally.
    assert result.graph.nodes["n4"]["status"] == NodeStatus.SUCCEEDED.value


def test_failed_candidate_does_not_remove_siblings():
    search = make_search(
        {"root": ["A", "B", "C"]},
        {"A": 0.9, "B": 0.8, "C": 0.7},
        failures={"A"},
        answers={"C"},
    )
    result = search.search("root", None)
    assert result.success
    statuses = {data["state"]: data["status"] for _, data in result.graph.nodes(data=True)}
    assert statuses["A"] == NodeStatus.FAILED.value
    assert statuses["C"] == NodeStatus.SUCCEEDED.value
    assert statuses["B"] == NodeStatus.DEAD_END.value


def test_intermediate_state_is_expanded_not_failed():
    search = make_search(
        {"root": ["A"], "A": ["A1"]},
        {"A": 0.5, "A1": 0.8},
        answers={"A1"},
    )
    result = search.search("root", None)
    assert result.success
    assert result.graph.nodes["n1"]["status"] == NodeStatus.EXPANDED.value


def test_empty_children_becomes_dead_end():
    search = make_search({"root": []}, {})
    result = search.search("root", None)
    assert not result.success
    assert result.graph.nodes["root"]["status"] == NodeStatus.DEAD_END.value
    assert result.reason == "frontier_exhausted"


def test_parent_exhausted_only_when_all_children_are_terminal_failures():
    search = make_search(
        {"root": ["A", "B"], "A": [], "B": []},
        {"A": 0.9, "B": 0.8},
        failures={"A", "B"},
    )
    result = search.search("root", None)
    assert result.graph.nodes["root"]["status"] == NodeStatus.EXHAUSTED.value


def test_max_depth_does_not_call_candidate_generator():
    generator = MappingGenerator({"root": ["should-not-be-generated"]})
    search = GlobalBestFirstSearch(
        generator, MappingEvaluator({}), SetVerifier(),
        SearchLimits(max_depth=0),
    )
    result = search.search("root", None)
    assert result.reason == "frontier_exhausted"
    assert result.graph.nodes["root"]["status"] == NodeStatus.EXHAUSTED.value


def test_max_expansions_preserves_untried_candidates_as_limit_reached():
    search = make_search(
        {"root": ["A", "B"], "A": ["A1"]},
        {"A": 0.9, "B": 0.8, "A1": 0.95},
        max_expansions=1,
    )
    result = search.search("root", None)
    assert result.reason == "max_expansions"
    assert result.graph.nodes["n1"]["status"] == NodeStatus.LIMIT_REACHED.value
    assert result.graph.nodes["n2"]["status"] == NodeStatus.LIMIT_REACHED.value


def test_max_nodes_preserves_existing_nodes():
    search = make_search(
        {"root": ["A", "B"]},
        {"A": 0.9, "B": 0.8},
        max_nodes=2,
    )
    result = search.search("root", None)
    assert result.reason == "max_nodes"
    assert result.graph.number_of_nodes() == 2


def test_evaluator_result_count_must_match_candidates():
    class BrokenEvaluator:
        def evaluate(self, states, problem):
            return []

    search = GlobalBestFirstSearch(
        MappingGenerator({"root": ["A"]}),
        BrokenEvaluator(),
        SetVerifier(),
    )
    with pytest.raises(ValueError, match="exactly one evaluation"):
        search.search("root", None)


def test_non_finite_scores_are_rejected():
    search = make_search({"root": ["A"]}, {"A": float("nan")})
    with pytest.raises(ValueError, match="finite"):
        search.search("root", None)


def test_reasoning_path_contains_parent_chain():
    search = make_search(
        {"root": ["A"], "A": ["A1"]},
        {"A": 0.5, "A1": 0.8},
        answers={"A1"},
    )
    result = search.search("root", None)
    assert search.reasoning.get_reasoning_path("n2") == ["A", "A1"]


def test_same_state_on_different_paths_is_explored_independently():
    search = make_search(
        {"root": ["A", "B"], "A": ["X"], "B": ["X"], "X": []},
        {"A": 0.9, "B": 0.8, "X": 0.7},
    )
    result = search.search("root", None)
    x_nodes = [
        data for _, data in result.graph.nodes(data=True)
        if data.get("state") == "X"
    ]
    assert len(x_nodes) == 2
    assert all(data["status"] == NodeStatus.DEAD_END.value for data in x_nodes)


def test_state_already_on_current_path_is_not_scheduled():
    search = make_search(
        {"root": ["A"], "A": ["root"]},
        {"A": 0.9, "root": 0.8},
    )
    result = search.search("root", None)
    assert result.graph.number_of_nodes() == 2
    assert result.graph.nodes["n1"]["state"] == "A"
    assert result.graph.nodes["n1"]["status"] == NodeStatus.DEAD_END.value
    assert result.reason == "frontier_exhausted"


def test_search_resets_graph_between_runs():
    search = make_search({"root": ["A"]}, {"A": 0.5}, answers={"A"})
    first = search.search("root", None)
    second = search.search("root", None)
    assert first.graph is not second.graph
    assert second.graph.number_of_nodes() == 2


def test_invalid_search_limits_are_rejected():
    with pytest.raises(ValueError):
        SearchLimits(max_nodes=0)



def test_solution_already_in_frontier_is_verified_at_expansion_limit():
    search = make_search(
        {"root": ["solution"]},
        {"solution": 1.0},
        answers={"solution"},
        max_expansions=1,
    )
    result = search.search("root", None)
    assert result.success
    assert result.solution == "solution"
    assert result.expansions == 1


def test_root_is_verified_when_expansion_limit_is_zero():
    search = make_search({}, {}, answers={"root"}, max_expansions=0)
    result = search.search("root", None)
    assert result.success
    assert result.solution == "root"
    assert result.expansions == 0


def test_max_nodes_reports_truncation_even_when_frontier_is_empty():
    search = make_search(
        {"root": ["A", "B", "C"]},
        {"A": 0.9, "B": 0.8, "C": 0.7},
        max_nodes=2,
    )
    result = search.search("root", None)
    assert result.reason == "max_nodes"
    assert result.graph.number_of_nodes() == 2
