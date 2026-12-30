"""Base evaluation value returned by state evaluators."""
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class BaseEvaluation:
    """A candidate evaluation represented by a finite ranking score."""

    score: float


# Backward-compatible name retained for existing imports.
Evaluation = BaseEvaluation
