"""Kiểm tra DFS bằng một mê cung đồ chơi rất nhỏ."""

from dataclasses import dataclass

from tree_of_thoughts.models import Candidate, Evaluation, ValidationResult
from tree_of_thoughts.search import DepthFirstSearch


@dataclass(frozen=True)
class ToyState:
    """Vị trí hiện tại trong mê cung thử nghiệm."""

    path: tuple[str, ...]


class ToyGenerator:
    """Tạo hai lối đi giả: một lối xấu và một lối tốt."""

    def generate(self, state, problem):
        """Nếu chưa đi quá hai bước thì tạo thêm hai lựa chọn để DFS thử."""
        del problem
        if len(state.path) >= 2:
            return []
        return [Candidate(ToyState(state.path + (choice,)), choice) for choice in ("bad", "good")]


class ToyEvaluator:
    """Đóng vai người gợi ý, thích lối đi có tên good hơn."""

    def evaluate(self, state, problem):
        """Cho điểm 1 nếu bước cuối là good, ngược lại cho điểm 0."""
        del problem
        return Evaluation(1.0 if state.path and state.path[-1] == "good" else 0.0)


class ToyValidator:
    """Đóng vai trọng tài: chỉ lối good mới là đích đúng."""

    def validate(self, state, problem):
        """Kiểm tra bước cuối của đường đi có phải good hay không."""
        del problem
        return ValidationResult(state.path[-1:] == ("good",), "not the goal")


def test_dfs_orders_children_by_evaluator_and_uses_validator():
    """DFS nên thử lối được chấm điểm cao trước và phải nhờ trọng tài xác nhận."""
    # search: bộ tìm kiếm DFS được lắp với Generator, Evaluator và Validator giả.
    search = DepthFirstSearch(
        generator=ToyGenerator(),
        evaluator=ToyEvaluator(),
        validator=ToyValidator(),
        is_terminal=lambda state: len(state.path) == 1,
        state_key=lambda state: "/".join(state.path),
    )
    # result: báo cáo cho biết DFS tìm thấy đường đi nào và đã tạo bao nhiêu nút.
    result = search.solve(problem=None, initial_state=ToyState(()))
    assert result.solved
    assert result.solution is not None
    assert result.solution.state.path == ("good",)


def test_node_budget_is_reported():
    """Khi chỉ cho phép một ô, DFS phải báo hết ngân sách thay vì tạo thêm."""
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
