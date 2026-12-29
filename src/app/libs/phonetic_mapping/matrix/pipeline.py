"""Build matrix statistics from the repository's MappingResult records."""
from __future__ import annotations

from dataclasses import dataclass
import re
from collections.abc import Sequence
from typing import TYPE_CHECKING, Literal

from .aggregator import aggregate_matrix
from .classifier import classify_observations
from .extractor import extract_observations
from .models import (
    ExtractionIssue,
    MatrixDefinition,
    MatrixStatistics,
    UnclassifiedObservation,
)
from .source_data import MATRIX_DEFINITION

if TYPE_CHECKING:
    from ..processor import MappingResult

Dialect = Literal["GB", "US"]


@dataclass(frozen=True, slots=True)
class MatrixPipelineResult:
    """Statistics plus diagnostics that must remain visible to the caller."""

    statistics: MatrixStatistics
    extraction_issues: tuple[ExtractionIssue, ...]
    unclassified_observations: tuple[UnclassifiedObservation, ...]
    words_without_ipa: tuple[str, ...]
    variants_without_alignment: tuple[tuple[str, int, str], ...]


def _matrix_grapheme_pattern(matrix: MatrixDefinition) -> str:
    """Create a longest-first regex for literal matrix graphemes.

    Split digraphs are represented by their first vowel letter in the aligned
    observations and resolved later using word context.
    """
    graphemes = {
        cell.grapheme
        for row in matrix.cells
        for cell in row
        if cell is not None and "..." not in cell.grapheme
    }
    ordered = sorted(graphemes, key=lambda value: (-len(value), value))
    return "|".join(re.escape(grapheme) for grapheme in ordered)


def build_matrix_statistics(
    results: Sequence[MappingResult],
    *,
    matrix: MatrixDefinition = MATRIX_DEFINITION,
    dialect: Dialect = "GB",
    example_limit: int = 5,
) -> MatrixPipelineResult:
    """Extract aligned vowel-grapheme occurrences and aggregate the matrix.

    All available IPA variants are included as separate observations. A word
    with no IPA, or a pronunciation variant without an alignment, is reported
    separately instead of being treated as a zero-count pronunciation.
    """
    pattern = _matrix_grapheme_pattern(matrix)
    observations = []
    extraction_issues: list[ExtractionIssue] = []
    words_without_ipa: list[str] = []
    variants_without_alignment: list[tuple[str, int, str]] = []

    for result in results:
        variants = result.phonetic_variants or (
            (result.phonetic,)
            if result.phonetic not in ("", "Not found", "Lookup error")
            else ()
        )
        if not variants:
            words_without_ipa.append(result.word)
            continue

        alignments = result.phonetic_variant_alignments
        if not alignments:
            alignments = (result.phonetic_alignment,)

        for variant_index, ipa in enumerate(variants):
            alignment = (
                alignments[variant_index]
                if variant_index < len(alignments)
                else ()
            )
            if not alignment:
                variants_without_alignment.append(
                    (result.word, variant_index, ipa)
                )
                continue

            extracted = extract_observations(
                result.word,
                ipa,
                alignment,
                pattern,
                variant_index=variant_index,
            )
            observations.extend(extracted.observations)
            extraction_issues.extend(extracted.issues)

    classification = classify_observations(
        tuple(observations),
        matrix,
        dialect=dialect,
    )
    statistics = aggregate_matrix(
        classification,
        matrix,
        example_limit=example_limit,
    )
    return MatrixPipelineResult(
        statistics=statistics,
        extraction_issues=tuple(extraction_issues),
        unclassified_observations=classification.unclassified,
        words_without_ipa=tuple(words_without_ipa),
        variants_without_alignment=tuple(variants_without_alignment),
    )
