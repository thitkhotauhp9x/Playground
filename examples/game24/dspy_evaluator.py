"""Bộ phận hỏi DSPy/LLM xem nhánh nào có vẻ đáng thử trước."""

from __future__ import annotations

from typing import Any

from examples.game24.domain import Game24Problem, Game24State
from tree_of_thoughts.models import Evaluation


class DSPyStateEvaluator:
    """Dùng AI làm người gợi ý thứ tự, không dùng AI làm trọng tài toán học."""

    def __init__(self, predictor: Any | None = None) -> None:
        """Nhận bộ dự đoán có sẵn hoặc tự tạo một bộ dự đoán DSPy.

        Trong kiểm thử, ta truyền một predictor giả để không cần Internet/API.
        Khi chạy thật, DSPy sẽ gửi nội dung đến mô hình ngôn ngữ đã cấu hình.
        """
        if predictor is None:
            try:
                import dspy
            except ImportError as error:
                raise RuntimeError("DSPy is required for this evaluator") from error

            # Signature: mô tả cho AI biết cần nhận dữ liệu nào và trả lời gì.
            class EvaluateGame24State(dspy.Signature):
                """Dặn AI chấm mức độ hứa hẹn của một tình trạng 24 Game."""

                target: str = dspy.InputField()
                remaining_values: str = dspy.InputField()
                score: float = dspy.OutputField(
                    desc="Heuristic score from 0.0 (poor) to 1.0 (promising)."
                )
                rationale: str = dspy.OutputField(desc="Concise reason for the heuristic score.")

            # predictor: bộ gọi mô hình AI theo bản mô tả Signature ở trên.
            predictor = dspy.Predict(EvaluateGame24State)
        self.predictor = predictor

    def evaluate(self, state: Game24State, problem: Game24Problem) -> Evaluation:
        """Gửi tình trạng cho AI, nhận điểm gợi ý và giới hạn điểm trong khoảng 0–1.

        Điểm 1 không có nghĩa là đã tìm ra đáp án. Nó chỉ có nghĩa AI muốn
        thử nhánh này sớm hơn. Validator vẫn phải tự kiểm tra kết quả cuối cùng.
        """
        # prediction: câu trả lời AI, gồm điểm score và lời giải thích rationale.
        prediction = self.predictor(
            target=str(problem.target),
            remaining_values=state.display(),
        )
        try:
            # score: điểm AI trả về, chuyển sang số thực để xử lý thống nhất.
            score = float(prediction.score)
        except (AttributeError, TypeError, ValueError) as error:
            raise ValueError("DSPy evaluator must return a numeric score") from error
        score = max(0.0, min(1.0, score))
        return Evaluation(score, str(getattr(prediction, "rationale", "")))
