from fractions import Fraction
from types import SimpleNamespace

import pytest

from examples.game24.domain import (
    Expression,
    Game24Problem,
    Game24State,
    Game24Validator,
    initial_state,
)
from examples.game24.dspy_evaluator import DSPyStateEvaluator
from examples.game24.solver import solution_text, solve_game24


@pytest.mark.parametrize(
    "numbers",
    [
        (3, 3, 8, 8),
        (1, 5, 5, 5),
        (4, 4, 10, 10),
        (6, 6, 6, 6),
        (1, 2, 3, 4),
    ],
)
def test_solver_returns_only_valid_solutions(numbers):
    _, result = solve_game24(numbers)
    if result.solution is not None:
        validation = Game24Validator().validate(result.solution.state, Game24Problem(numbers))
        assert validation.valid
        assert result.solution.state.expressions[0].evaluate() == 24


def test_known_fractional_solution_is_found():
    _, result = solve_game24((3, 3, 8, 8))
    assert result.solved
    assert result.solution is not None
    assert result.solution.state.expressions[0].evaluate() == Fraction(24)
    assert solution_text(result) is not None


def test_validator_rejects_wrong_number_multiplicity():
    problem = Game24Problem((3, 3, 8, 8))
    expression = Expression.combine(
        "*",
        Expression.leaf(3),
        Expression.combine("+", Expression.leaf(8), Expression.leaf(8)),
    )
    result = Game24Validator().validate(Game24State((expression,)), problem)
    assert not result.valid
    assert "exactly once" in result.reason


def test_validator_rejects_wrong_target():
    problem = Game24Problem((3, 3, 8, 8))
    expression = Expression.combine(
        "+",
        Expression.leaf(3),
        Expression.combine(
            "+",
            Expression.leaf(3),
            Expression.combine("+", Expression.leaf(8), Expression.leaf(8)),
        ),
    )
    result = Game24Validator().validate(Game24State((expression,)), problem)
    assert not result.valid
    assert "not 24" in result.reason


def test_problem_requires_four_numbers():
    with pytest.raises(ValueError, match="exactly four"):
        Game24Problem((1, 2, 3))  # type: ignore[arg-type]


def test_initial_state_preserves_all_input_numbers():
    state = initial_state(Game24Problem((3, 3, 8, 8)))
    assert len(state.expressions) == 4
    assert sorted(item.evaluate() for item in state.expressions) == [3, 3, 8, 8]


def test_unsolvable_input_exhausts_frontier_without_false_positive():
    _, result = solve_game24((1, 1, 1, 1))
    assert not result.solved
    assert result.stop_reason == "frontier_exhausted"


def test_dspy_adapter_clamps_heuristic_score_without_validating_solution():
    evaluator = DSPyStateEvaluator(
        predictor=lambda **_: SimpleNamespace(score=1.7, rationale="Promising branch")
    )
    problem = Game24Problem((3, 3, 8, 8))
    evaluation = evaluator.evaluate(initial_state(problem), problem)
    assert evaluation.score == 1.0
    assert evaluation.rationale == "Promising branch"
