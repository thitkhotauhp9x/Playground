"""Aggregate classified phonetic observations without conflating count units."""
from __future__ import annotations

from collections import defaultdict

from .models import (
    CellStatistics,
    ClassificationResult,
    MatrixDefinition,
    MatrixStatistics,
)


def aggregate_matrix(
    classification: ClassificationResult,
    matrix: MatrixDefinition,
    *,
    example_limit: int = 5,
) -> MatrixStatistics:
    """Aggregate occurrence, unique-word, and pronunciation-variant counts.

    Occurrence percentages use all classified observations as denominator.
    Unique-word percentages use all distinct classified words as denominator.
    Variants are distinct by (case-folded word, variant index, source IPA).
    Unclassified observations are excluded from cell denominators and reported
    separately so they cannot silently distort the percentages.
    """
    if example_limit < 0:
        raise ValueError("example_limit must be non-negative")

    by_cell = defaultdict(list)
    for item in classification.classified:
        if not (0 <= item.row < 6 and 0 <= item.column < 9):
            raise ValueError("Classified observation has an out-of-range matrix coordinate")
        cell = matrix.cells[item.row][item.column]
        if cell is None:
            raise ValueError("Classified observation points to an undefined matrix cell")
        observation = item.observation
        if (
            cell.grapheme.casefold() != observation.grapheme.casefold()
            or cell.phoneme != observation.phoneme
            or cell.tier != item.tier
        ):
            raise ValueError("Classified observation does not match its matrix cell")
        by_cell[(item.row, item.column)].append(observation)

    total_occurrences = len(classification.classified)
    all_words = {item.observation.word.casefold() for item in classification.classified}
    all_variants = {
        (item.observation.word.casefold(), item.observation.variant_index, item.observation.ipa)
        for item in classification.classified
    }
    total_unique_words = len(all_words)

    cell_statistics = []
    for row_index, row in enumerate(matrix.cells):
        for column_index, cell in enumerate(row):
            if cell is None:
                continue
            observations = by_cell[(row_index, column_index)]
            words = {observation.word.casefold() for observation in observations}
            variants = {
                (observation.word.casefold(), observation.variant_index, observation.ipa)
                for observation in observations
            }
            examples = tuple(sorted(
                {observation.word for observation in observations},
                key=str.casefold,
            )[:example_limit])
            occurrence_count = len(observations)
            unique_word_count = len(words)
            cell_statistics.append(CellStatistics(
                row=row_index,
                column=column_index,
                grapheme=cell.grapheme,
                phoneme=cell.phoneme,
                tier=cell.tier,
                occurrence_count=occurrence_count,
                unique_word_count=unique_word_count,
                pronunciation_variant_count=len(variants),
                occurrence_percentage=(
                    occurrence_count / total_occurrences * 100 if total_occurrences else 0.0
                ),
                unique_word_percentage=(
                    unique_word_count / total_unique_words * 100 if total_unique_words else 0.0
                ),
                examples=examples,
            ))

    return MatrixStatistics(
        cells=tuple(cell_statistics),
        total_occurrences=total_occurrences,
        total_unique_words=total_unique_words,
        total_pronunciation_variants=len(all_variants),
        unclassified_observation_count=len(classification.unclassified),
    )