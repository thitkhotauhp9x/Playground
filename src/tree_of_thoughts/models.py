"""Những kiểu dữ liệu cơ bản mà bộ tìm kiếm Tree of Thoughts sử dụng.

Các lớp ở đây giống như những chiếc hộp có nhãn: mỗi hộp giữ một loại thông tin
để các bộ phận khác hiểu nhau mà không cần biết chi tiết của bài toán.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass, field
from enum import StrEnum
from typing import Generic, Protocol, TypeVar

# ProblemT là kiểu dữ liệu mô tả đề bài; StateT là kiểu dữ liệu mô tả tình trạng
# hiện tại khi đang giải đề. Dùng TypeVar để framework không bị khóa vào Game24.
ProblemT = TypeVar("ProblemT")
StateT = TypeVar("StateT")


class NodeStatus(StrEnum):
    """Cho biết một nút trong cây tìm kiếm đang ở giai đoạn nào."""

    PENDING = "pending"  # Đang chờ được xem xét.
    EXPANDED = "expanded"  # Đã thử tạo các bước tiếp theo.
    SOLUTION = "solution"  # Đã được kiểm tra và là lời giải đúng.
    DEAD_END = "dead_end"  # Không thể đi tiếp hoặc không phải lời giải.


@dataclass(frozen=True, slots=True)
class Candidate(Generic[StateT]):
    """Một lựa chọn mới mà bộ tạo ý tưởng đề nghị thử."""

    state: StateT  # Tình trạng mới sau khi thực hiện một bước.
    thought: str  # Lời giải thích ngắn về bước vừa thực hiện.


@dataclass(frozen=True, slots=True)
class Evaluation:
    """Điểm gợi ý để xếp thứ tự thử các lựa chọn, không phải giấy chứng nhận đúng."""

    score: float  # Điểm càng cao thì thường được thử trước.
    rationale: str = ""  # Lý do chấm điểm, nếu có.


@dataclass(frozen=True, slots=True)
class ValidationResult:
    """Kết quả kiểm tra thật: lựa chọn có đúng quy tắc bài toán hay không."""

    valid: bool  # True nghĩa là vượt qua kiểm tra.
    reason: str = ""  # Giải thích vì sao đúng hoặc vì sao bị từ chối.


@dataclass(slots=True)
class SearchNode(Generic[StateT]):
    """Một ô trong cây: lưu tình trạng, cha, các con và thông tin tìm kiếm."""

    node_id: str  # Mã riêng để phân biệt ô này với các ô khác.
    state: StateT  # Tình trạng của bài toán tại ô này.
    parent_id: str | None  # Mã ô đã tạo ra ô này; ô đầu tiên không có cha.
    thought: str | None  # Bước suy nghĩ đã đưa ta đến ô này.
    depth: int  # Ô này cách ô bắt đầu bao nhiêu bước.
    score: float = 0.0  # Điểm gợi ý do Evaluator chấm.
    rationale: str = ""  # Lý do chấm điểm.
    status: NodeStatus = NodeStatus.PENDING  # Trạng thái hiện tại của ô.
    children: list[str] = field(default_factory=list)  # Mã các ô con được tạo ra.


@dataclass(frozen=True, slots=True)
class SearchResult(Generic[StateT]):
    """Bản báo cáo sau khi bộ tìm kiếm dừng lại."""

    solution: SearchNode[StateT] | None  # Ô chứa lời giải; None nếu chưa tìm thấy.
    nodes: tuple[SearchNode[StateT], ...]  # Tất cả ô đã tạo trong cây.
    expanded_nodes: int  # Số ô đã được mở ra để tìm bước tiếp theo.
    generated_nodes: int  # Tổng số ô đã tạo, tính cả ô bắt đầu.
    stop_reason: str  # Lý do dừng: tìm thấy lời giải, hết nhánh hoặc hết ngân sách.

    @property
    def solved(self) -> bool:
        """Trả lời nhanh câu hỏi: đã tìm thấy lời giải chưa?"""

        return self.solution is not None


class ThoughtGenerator(Protocol[ProblemT, StateT]):
    """Bộ phận nghĩ ra các bước tiếp theo; mỗi bài toán có thể tự viết bộ phận này."""

    def generate(self, state: StateT, problem: ProblemT) -> Iterable[Candidate[StateT]]:
        """Nhận tình trạng hiện tại và đưa ra những lựa chọn có thể thử."""


class StateEvaluator(Protocol[ProblemT, StateT]):
    """Bộ phận chấm điểm để gợi ý nên thử lựa chọn nào trước."""

    def evaluate(self, state: StateT, problem: ProblemT) -> Evaluation:
        """Chấm một tình trạng; điểm này chỉ để xếp thứ tự, không xác nhận đúng sai."""


class SolutionValidator(Protocol[ProblemT, StateT]):
    """Người kiểm tra cuối cùng, dùng quy tắc chính xác của bài toán."""

    def validate(self, state: StateT, problem: ProblemT) -> ValidationResult:
        """Kiểm tra tình trạng có thật sự là lời giải hợp lệ hay không."""
