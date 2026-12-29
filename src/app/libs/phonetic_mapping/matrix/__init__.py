"""Tools for building phonetic spelling-to-sound matrices."""
from .aggregator import aggregate_matrix
from .classifier import classify_observations
from .extractor import extract_observations
from .renderer import render_matrix_html
from .models import (
    CellStatistics,
    ClassificationResult,
    ClassifiedObservation,
    ExtractionIssue,
    ExtractionResult,
    MatrixCell,
    MatrixDefinition,
    MatrixObservation,
    MatrixStatistics,
    UnclassifiedObservation,
)

__all__ = [
    "CellStatistics",
    "ClassificationResult",
    "ClassifiedObservation",
    "ExtractionIssue",
    "ExtractionResult",
    "MatrixCell",
    "MatrixDefinition",
    "MatrixObservation",
    "MatrixStatistics",
    "UnclassifiedObservation",
    "aggregate_matrix",
    "classify_observations",
    "extract_observations",
    "render_matrix_html",
]
