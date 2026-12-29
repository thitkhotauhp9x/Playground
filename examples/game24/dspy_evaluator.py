from __future__ import annotations

from typing import Any

from examples.game24.domain import Game24Problem, Game24State
from tree_of_thoughts.models import Evaluation


class DSPyStateEvaluator:
    """DSPy heuristic adapter. It cannot validate mathematical correctness."""

    def __init__(self, predictor: Any | None = None) -> None:
        if predictor is None:
            try:
                import dspy
            except ImportError as error:
                raise RuntimeError("DSPy is required for this evaluator") from error

            class EvaluateGame24State(dspy.Signature):
                """Rate how promising a partial state is for reaching the target."""

                target: str = dspy.InputField()
                remaining_values: str = dspy.InputField()
                score: float = dspy.OutputField(
                    desc="Heuristic score from 0.0 (poor) to 1.0 (promising)."
                )
                rationale: str = dspy.OutputField(desc="Concise reason for the heuristic score.")

            predictor = dspy.Predict(EvaluateGame24State)
        self.predictor = predictor

    def evaluate(self, state: Game24State, problem: Game24Problem) -> Evaluation:
        prediction = self.predictor(
            target=str(problem.target),
            remaining_values=state.display(),
        )
        try:
            score = float(prediction.score)
        except (AttributeError, TypeError, ValueError) as error:
            raise ValueError("DSPy evaluator must return a numeric score") from error
        score = max(0.0, min(1.0, score))
        return Evaluation(score, str(getattr(prediction, "rationale", "")))
