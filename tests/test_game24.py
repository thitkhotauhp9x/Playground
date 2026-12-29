"""Các bài kiểm tra để chắc chắn trò chơi không đưa ra đáp án sai."""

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
    """Thử nhiều bộ số; nếu solver đưa lời giải thì trọng tài phải xác nhận được."""
    # result: kết quả solver; dấu _ bỏ qua đề bài vì kiểm thử chỉ cần kết quả.
    _, result = solve_game24(numbers)
    if result.solution is not None:
        # validation: kết quả trọng tài kiểm tra lời giải mà solver tìm được.
        validation = Game24Validator().validate(result.solution.state, Game24Problem(numbers))
        assert validation.valid
        assert result.solution.state.expressions[0].evaluate() == 24


def test_known_fractional_solution_is_found():
    """Kiểm tra bộ 3, 3, 8, 8 có tìm được lời giải cần dùng phân số hay không."""
    _, result = solve_game24((3, 3, 8, 8))
    assert result.solved
    assert result.solution is not None
    assert result.solution.state.expressions[0].evaluate() == Fraction(24)
    assert solution_text(result) is not None


def test_validator_rejects_wrong_number_multiplicity():
    """Trọng tài phải từ chối phép tính dùng thừa số 8 và bỏ quên một số 3."""
    # problem: bộ số gốc dùng làm căn cứ cho phép kiểm tra.
    problem = Game24Problem((3, 3, 8, 8))
    # expression: phép tính cố ý được dựng để kiểm tra trường hợp không hợp lệ.
    expression = Expression.combine(
        "*",
        Expression.leaf(3),
        Expression.combine("+", Expression.leaf(8), Expression.leaf(8)),
    )
    # result: kết luận của Validator đối với biểu thức thử nghiệm.
    result = Game24Validator().validate(Game24State((expression,)), problem)
    assert not result.valid
    assert "exactly once" in result.reason


def test_validator_rejects_wrong_target():
    """Trọng tài phải từ chối biểu thức dùng đủ số nhưng kết quả không phải 24."""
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
    """Đề bài phải có đúng bốn số; thiếu số thì cần báo lỗi."""
    with pytest.raises(ValueError, match="exactly four"):
        Game24Problem((1, 2, 3))  # type: ignore[arg-type]


def test_initial_state_preserves_all_input_numbers():
    """Bốn số lúc bắt đầu phải còn nguyên vẹn, chưa bị mất hay bị tính gộp."""
    # state: trạng thái khởi đầu sau khi đưa bốn số lên bàn.
    state = initial_state(Game24Problem((3, 3, 8, 8)))
    assert len(state.expressions) == 4
    assert sorted(item.evaluate() for item in state.expressions) == [3, 3, 8, 8]


def test_unsolvable_input_exhausts_frontier_without_false_positive():
    """Với bộ số không giải được, solver phải báo hết đường thử chứ không bịa đáp án."""
    _, result = solve_game24((1, 1, 1, 1))
    assert not result.solved
    assert result.stop_reason == "frontier_exhausted"


def test_dspy_adapter_clamps_heuristic_score_without_validating_solution():
    """AI chấm 1.7 thì adapter phải chặn về 1.0; điểm cao không phải đáp án đúng."""
    # evaluator: bộ chấm DSPy dùng predictor giả để kiểm thử mà không gọi API.
    evaluator = DSPyStateEvaluator(
        predictor=lambda **_: SimpleNamespace(score=1.7, rationale="Promising branch")
    )
    problem = Game24Problem((3, 3, 8, 8))
    # evaluation: điểm và lý do mà adapter nhận được sau khi xử lý câu trả lời giả.
    evaluation = evaluator.evaluate(initial_state(problem), problem)
    assert evaluation.score == 1.0
    assert evaluation.rationale == "Promising branch"
