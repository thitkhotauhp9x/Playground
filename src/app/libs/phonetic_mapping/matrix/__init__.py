"""Tools for building phonetic spelling-to-sound matrices."""
from .classifier import classify_observations
from .extractor import extract_observations
from .models import (
    ClassificationResult,
    ClassifiedObservation,
    ExtractionIssue,
    ExtractionResult,
    MatrixCell,
    MatrixDefinition,
    MatrixObservation,
    UnclassifiedObservation,
)

__all__ = [
    "ClassificationResult",
    "ClassifiedObservation",
    "ExtractionIssue",
    "ExtractionResult",
    "MatrixCell",
    "MatrixDefinition",
    "MatrixObservation",
    "UnclassifiedObservation",
    "classify_observations",
    "extract_observations",
]
