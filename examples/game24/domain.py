"""Các quy tắc riêng của trò chơi 24.

Bốn số giống như bốn thẻ bài. Mỗi lượt ta lấy hai thẻ, cộng/trừ/nhân/chia
để tạo thành một thẻ mới. Cuối cùng phải còn đúng một thẻ mang giá trị 24.
"""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
from itertools import combinations

from tree_of_thoughts.models import Candidate, Evaluation, ValidationResult


@dataclass(frozen=True, slots=True)
class Expression:
    """Một phép tính được lưu thành cây, thay vì chỉ lưu thành dòng chữ.

    Ví dụ (8 / (3 - 8/3)) có một nút phép chia, bên trong là hai nhánh con.
    """

    literal: Fraction | None = None
    operator: str | None = None
    left: Expression | None = None
    right: Expression | None = None

    @classmethod
    def leaf(cls, value: int | Fraction) -> Expression:
        """Tạo một chiếc lá chỉ chứa một số, chưa thực hiện phép tính nào."""

        return cls(literal=Fraction(value))

    @classmethod
    def combine(cls, operator: str, left: Expression, right: Expression) -> Expression:
        """Ghép hai cây phép tính thành một cây lớn hơn bằng phép toán đã chọn."""

        return cls(operator=operator, left=left, right=right)

    def evaluate(self) -> Fraction:
        """Tính giá trị của cây từ dưới lên và giữ kết quả chính xác.

        Fraction giữ phân số như 1/3 thay vì đổi thành số thập phân gần đúng.
        """
        # Nếu đây là chiếc lá thì giá trị đã có sẵn, không cần tính tiếp.
        if self.literal is not None:
            return self.literal
        if self.left is None or self.right is None or self.operator is None:
            raise ValueError("Malformed expression tree")

        # Tính hai nhánh con trước, giống cách giải phép tính trong ngoặc.
        # left/right: giá trị chính xác của hai nhánh con trước phép toán hiện tại.
        left, right = self.left.evaluate(), self.right.evaluate()
        if self.operator == "+":
            return left + right
        if self.operator == "-":
            return left - right
        if self.operator == "*":
            return left * right
        if self.operator == "/":
            if right == 0:
                raise ZeroDivisionError("Division by zero")
            return left / right
        raise ValueError(f"Unsupported operator: {self.operator}")

    def render(self) -> str:
        """Đổi cây phép tính thành chữ để con người đọc được."""

        if self.literal is not None:
            if self.literal.denominator == 1:
                return str(self.literal.numerator)
            return f"({self.literal.numerator}/{self.literal.denominator})"
        if self.left is None or self.right is None or self.operator is None:
            raise ValueError("Malformed expression tree")
        return f"({self.left.render()} {self.operator} {self.right.render()})"

    def leaves(self) -> tuple[Fraction, ...]:
        """Nhặt tất cả số ban đầu ở các chiếc lá để kiểm tra có dùng thiếu/thừa không."""

        if self.literal is not None:
            return (self.literal,)
        if self.left is None or self.right is None:
            raise ValueError("Malformed expression tree")
        return self.left.leaves() + self.right.leaves()


@dataclass(frozen=True, slots=True)
class Game24Problem:
    """Đề bài: bốn số cần dùng và con số đích mặc định là 24."""

    numbers: tuple[int, int, int, int]
    target: Fraction = Fraction(24)

    def __post_init__(self) -> None:
        """Báo lỗi ngay nếu đề bài không có đủ bốn số."""

        if len(self.numbers) != 4:
            raise ValueError("Game24 requires exactly four input numbers")


@dataclass(frozen=True, slots=True)
class Game24State:
    """Tình trạng hiện tại: những số/thẻ phép tính còn lại trên bàn."""

    expressions: tuple[Expression, ...]

    @property
    def terminal(self) -> bool:
        """Cho biết đã còn đúng một thẻ hay chưa – tức đã đến bước cuối."""

        return len(self.expressions) == 1

    def display(self) -> str:
        """Viết tất cả thẻ đang có thành chữ để gửi cho bộ chấm điểm."""

        # values: các dòng hiển thị cho từng thẻ còn trên bàn.
        values = (f"{item.render()} = {item.evaluate()}" for item in self.expressions)
        return "[" + ", ".join(values) + "]"


def initial_state(problem: Game24Problem) -> Game24State:
    """Đặt bốn số ban đầu lên bàn; mỗi số trở thành một chiếc lá riêng."""

    # Mỗi number được đổi thành một Expression lá; tuple là bốn thẻ ban đầu.
    return Game24State(tuple(Expression.leaf(number) for number in problem.numbers))


def state_key(state: Game24State) -> str:
    """Tạo tên đại diện cho tình trạng để nhận ra nếu đã gặp tình trạng đó.

    Sắp xếp các thẻ trước khi ghép tên để [3, 8] và [8, 3] được xem là giống nhau.
    """

    # Các biểu thức được sắp xếp rồi ghép bằng | để tạo khóa so sánh ổn định.
    return "|".join(sorted(expression.render() for expression in state.expressions))


class Game24Generator:
    """Tạo tất cả nước đi hợp lệ có thể thử từ các thẻ đang có."""

    def generate(self, state: Game24State, problem: Game24Problem) -> list[Candidate[Game24State]]:
        """Lấy từng cặp thẻ, thử phép toán và trả về những tình trạng mới.

        Ví dụ với hai thẻ 3 và 8, thử 3+8, 3*8, 3-8, 8-3,
        3/8 và 8/3. Không chia cho 0. Những tình trạng trùng nhau chỉ giữ một.
        """
        del problem  # Generator chỉ cần tình trạng hiện tại, không cần thông tin đích.
        # candidates: nơi gom tất cả tình trạng mới có thể đi tới.
        candidates: list[Candidate[Game24State]] = []
        # seen: các khóa trạng thái đã sinh trong lượt này, tránh ứng viên trùng.
        seen: set[str] = set()

        # Chọn từng cặp thẻ khác nhau; combinations không tạo cặp lặp lại.
        for i, j in combinations(range(len(state.expressions)), 2):
            # left/right: hai thẻ được chọn để kết hợp trong lượt này.
            left, right = state.expressions[i], state.expressions[j]
            # rest: những thẻ không được chọn; chúng sẽ được giữ nguyên.
            rest = [value for index, value in enumerate(state.expressions) if index not in (i, j)]
            # operations: các phép toán và thứ tự hai vế cần thử với cặp thẻ.
            operations = [
                ("+", left, right),
                ("*", left, right),
                ("-", left, right),
                ("-", right, left),
            ]

            # Phép chia chỉ hợp lệ khi số ở mẫu khác 0.
            if right.evaluate() != 0:
                operations.append(("/", left, right))
            if left.evaluate() != 0:
                operations.append(("/", right, left))

            for operator, first, second in operations:
                # expression: cây biểu thức mới tạo từ phép toán đang thử.
                expression = Expression.combine(operator, first, second)
                expression.evaluate()  # Tính thử để phát hiện phép tính không hợp lệ.
                # next_state: bàn chơi mới, gồm thẻ còn lại và thẻ kết quả.
                next_state = Game24State(tuple(rest + [expression]))
                # key: mã nhận diện bàn chơi mới để phát hiện bản sao.
                key = state_key(next_state)
                if key in seen:
                    continue
                seen.add(key)
                candidates.append(
                    Candidate(
                        next_state,
                        f"Combine {first.render()} {operator} {second.render()} -> {expression.render()}",
                    )
                )
        return candidates


class NeutralEvaluator:
    """Bộ chấm điểm đơn giản để chạy mà không cần gọi AI."""

    def evaluate(self, state: Game24State, problem: Game24Problem) -> Evaluation:
        """Cho mọi lựa chọn cùng điểm; nhờ vậy thứ tự sinh ban đầu được giữ nguyên."""

        del state, problem
        return Evaluation(0.0, "Neutral baseline; no LLM ranking applied.")


class Game24Validator:
    """Trọng tài kiểm tra đáp án 24 Game bằng phép tính chính xác."""

    def validate(self, state: Game24State, problem: Game24Problem) -> ValidationResult:
        """Kiểm tra còn một biểu thức, dùng đủ bốn số đúng một lần và bằng 24."""

        if not state.terminal:
            return ValidationResult(False, "A solution must contain exactly one expression.")
        # expression: biểu thức cuối cùng cần kiểm tra.
        expression = state.expressions[0]
        try:
            # actual: kết quả tính chính xác của biểu thức.
            actual = expression.evaluate()
        except (ValueError, ZeroDivisionError) as error:
            return ValidationResult(False, str(error))

        # So sánh danh sách số ban đầu với các số ở lá; số lặp cũng phải khớp.
        # expected: bốn số đầu vào được đổi sang Fraction để so sánh chính xác.
        expected = sorted(Fraction(number) for number in problem.numbers)
        if sorted(expression.leaves()) != expected:
            return ValidationResult(False, "Each input number must be used exactly once.")
        if actual != problem.target:
            return ValidationResult(False, f"Expression evaluates to {actual}, not {problem.target}.")
        return ValidationResult(True, f"Verified exactly: {actual} = {problem.target}.")
