"""Tools for building phonetic spelling-to-sound matrices."""
from .aggregator import aggregate_matrix
from .classifier import classify_observations
from .extractor import extract_observations
from .pipeline import MatrixPipelineResult, build_matrix_statistics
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
    PhonemeStatistics,
    UnclassifiedObservation,
)
from .renderer import render_matrix_html
from .source_data import MATRIX_DEFINITION

__all__ = [
    "CellStatistics",
    "ClassificationResult",
    "ClassifiedObservation",
    "ExtractionIssue",
    "ExtractionResult",
    "MATRIX_DEFINITION",
    "MatrixCell",
    "MatrixDefinition",
    "MatrixObservation",
    "MatrixPipelineResult",
    "MatrixStatistics",
    "PhonemeStatistics",
    "UnclassifiedObservation",
    "aggregate_matrix",
    "build_matrix_statistics",
    "classify_observations",
    "extract_observations",
    "render_matrix_html",
]
