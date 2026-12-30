"""Chương trình kết nối các bộ phận để giải một ván 24 Game."""

from __future__ import annotations

from examples.game24.domain import (
    Game24Generator,
    Game24Problem,
    Game24Validator,
    NeutralEvaluator,
    initial_state,
    state_key,
)
from tree_of_thoughts.search import DepthFirstSearch


def solve_game24(numbers, *, evaluator=None, max_nodes: int = 100_000):
    """Lắp Generator, Evaluator, Validator vào DFS rồi bắt đầu giải.

    Có thể truyền DSPy Evaluator để AI xếp thứ tự nhánh. Nếu không truyền,
    chương trình dùng NeutralEvaluator và vẫn giải được mà không cần API key.
    """
    # problem: đề bài gồm bốn số đầu vào và mục tiêu 24.
    problem = Game24Problem(numbers=numbers)
    # search: bộ máy DFS đã được lắp Generator, Evaluator và Validator.
    search = DepthFirstSearch(
        generator=Game24Generator(),
        evaluator=evaluator or NeutralEvaluator(),
        validator=Game24Validator(),
        is_terminal=lambda state: state.terminal,
        state_key=state_key,
        max_nodes=max_nodes,
        max_depth=3,
    )
    return problem, search.solve(problem, initial_state(problem))


def solution_text(result) -> str | None:
    """Lấy lời giải đã được kiểm tra và đổi thành dòng chữ dễ đọc.

    Nếu chưa tìm thấy lời giải, trả về None thay vì tự bịa ra một biểu thức.
    """
    if result.solution is None:
        return None
    # expression: biểu thức duy nhất đã được trọng tài xác nhận.
    expression = result.solution.state.expressions[0]
    return f"{expression.render()} = {expression.evaluate()}"


def main() -> None:
    """Đọc số từ dòng lệnh, tùy chọn bật DSPy, rồi chạy trò chơi."""

    import argparse

    # parser: công cụ đọc các tham số người dùng nhập ở Terminal.
    parser = argparse.ArgumentParser(description="Solve a 24 Game instance with Hybrid ToT.")
    parser.add_argument("numbers", nargs=4, type=int)
    parser.add_argument("--max-nodes", type=int, default=100_000)
    parser.add_argument("--dspy-model", help="Optional DSPy LM identifier")
    # args: các giá trị tham số vừa đọc, như numbers và --dspy-model.
    args = parser.parse_args()

    # evaluator: bộ chấm điểm; None nghĩa là dùng bộ chấm mặc định không gọi AI.
    evaluator = None
    if args.dspy_model:
        try:
            import dspy
        except ImportError as error:
            raise SystemExit("DSPy is not installed.") from error

        # Chỉ cấu hình AI khi người chạy yêu cầu; mặc định không gọi dịch vụ bên ngoài.
        dspy.configure(lm=dspy.LM(args.dspy_model))
        from examples.game24.dspy_evaluator import DSPyStateEvaluator

        evaluator = DSPyStateEvaluator()

    # result: báo cáo tìm kiếm; dấu _ nhận problem vì đoạn in kết quả không cần dùng nó.
    _, result = solve_game24(tuple(args.numbers), evaluator=evaluator, max_nodes=args.max_nodes)
    print(f"Stop reason: {result.stop_reason}")
    print(f"Generated nodes: {result.generated_nodes}")
    print(f"Expanded nodes: {result.expanded_nodes}")
    print(f"Solution: {solution_text(result) or 'No verified solution found.'}")


if __name__ == "__main__":
    main()
