"""Chiến lược tìm kiếm cho cây suy nghĩ (Tree of Thoughts).

DFS giống như đi trong mê cung: chọn một lối, đi sâu hết mức có thể,
nếu lối đó không đúng thì quay lại thử lối khác.
"""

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
    """Tìm kiếm theo chiều sâu: đi sâu một nhánh rồi mới thử nhánh bên cạnh."""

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
        """Lắp các bộ phận của cuộc tìm kiếm và đặt giới hạn an toàn.

        generator tạo bước đi, evaluator xếp thứ tự, validator kiểm tra đáp án.
        is_terminal báo đã đến bước cuối chưa; state_key tạo tên để nhận ra
        những tình trạng giống nhau. Hai giới hạn giúp tránh tìm mãi không dừng.
        """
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
        """Bắt đầu từ đề bài, lần lượt thử các nhánh và trả về báo cáo kết quả.

        Stack là chồng đĩa: ta luôn lấy chiếc được đặt lên trên cùng ra trước.
        Vì vậy, các lựa chọn được xếp điểm rồi đưa vào Stack theo thứ tự ngược.
        Điểm của Evaluator chỉ quyết định thử trước hay sau; Validator mới quyết định đúng.
        """
        # Tạo ô gốc – giống vị trí bắt đầu trong mê cung.
        # evaluation: điểm gợi ý và lý do chấm cho tình trạng bắt đầu.
        evaluation = self.evaluator.evaluate(initial_state, problem)
        # root: nút gốc của cây, đại diện cho đề bài chưa làm bước nào.
        root = SearchNode(
            node_id="n0",
            state=initial_state,
            parent_id=None,
            thought=None,
            depth=0,
            score=evaluation.score,
            rationale=evaluation.rationale,
        )
        # nodes: từ điển tra mã nút -> dữ liệu nút, để tìm lại nút thật nhanh.
        nodes: dict[str, SearchNode[StateT]] = {root.node_id: root}
        # Nhớ các tình trạng đã gặp để không đi vòng quanh cùng một chỗ.
        # seen: tập các trạng thái đã gặp; tránh tạo lại một trạng thái cũ.
        seen = {self.state_key(initial_state)}
        # stack: chồng mã nút đang chờ thử; phần tử cuối sẽ được lấy ra trước.
        stack = [root.node_id]
        # expanded: số nút đã mở để tìm các bước đi tiếp theo.
        expanded = 0
        # generated: tổng số nút đã tạo, tính cả nút gốc.
        generated = 1
        # solution: nút lời giải đầu tiên được Validator xác nhận; None nếu chưa có.
        solution: SearchNode[StateT] | None = None
        # budget_exhausted: đánh dấu đã chạm giới hạn số nút cho phép.
        budget_exhausted = False

        # Chừng nào còn ô trong Stack, ta vẫn còn đường để thử.
        while stack:
            # node: nút vừa lấy khỏi chồng để xử lý ở lượt hiện tại.
            node = nodes[stack.pop()]

            # Nếu đã đến bước cuối, nhờ Validator kiểm tra đáp án.
            if self.is_terminal(node.state):
                # validation: kết quả kiểm tra chính xác của trọng tài.
                validation = self.validator.validate(node.state, problem)
                if validation.valid:
                    node.status = NodeStatus.SOLUTION
                    solution = node
                    break
                node.status = NodeStatus.DEAD_END
                node.rationale = validation.reason or node.rationale
                continue

            # Không đi sâu hơn giới hạn đã đặt.
            if node.depth >= self.max_depth:
                node.status = NodeStatus.DEAD_END
                continue
            if generated >= self.max_nodes:
                budget_exhausted = True
                continue

            # Xin Generator liệt kê những bước có thể đi từ ô hiện tại.
            # candidates: mọi nước đi mà Generator đề xuất từ nút hiện tại.
            candidates = list(self.generator.generate(node.state, problem))
            # ranked: danh sách nút con kèm điểm và thứ tự sinh để sắp xếp.
            ranked: list[tuple[float, int, SearchNode[StateT]]] = []
            for index, candidate in enumerate(candidates):
                # key: chuỗi nhận diện trạng thái của lựa chọn này.
                key = self.state_key(candidate.state)
                if key in seen:
                    continue
                seen.add(key)

                # Chấm điểm từng lựa chọn, nhưng chưa coi nó là đáp án đúng.
                # child_eval: điểm gợi ý của nút con, không phải kết quả đúng/sai.
                child_eval = self.evaluator.evaluate(candidate.state, problem)
                # child: nút con được tạo ra sau khi thực hiện candidate.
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

                # Nếu đã tạo đủ số ô cho phép thì dừng tạo thêm để bảo vệ tài nguyên.
                if generated >= self.max_nodes:
                    if index < len(candidates) - 1:
                        budget_exhausted = True
                    break

            node.status = NodeStatus.EXPANDED if ranked else NodeStatus.DEAD_END
            expanded += 1

            # Stack lấy phần tử cuối trước: xếp điểm thấp lên trước,
            # điểm cao lên sau để nhánh có điểm cao được thử trước.
            ranked.sort(key=lambda item: (item[0], item[1]))
            stack.extend(child.node_id for _, _, child in ranked)

        # Nói rõ vì sao cuộc tìm kiếm kết thúc để người dùng không hiểu nhầm.
        # reason: mã giải thích vì sao vòng tìm kiếm phải dừng.
        reason = "solution_found" if solution else (
            "max_nodes" if budget_exhausted else "frontier_exhausted"
        )
        return SearchResult(solution, tuple(nodes.values()), expanded, generated, reason)
