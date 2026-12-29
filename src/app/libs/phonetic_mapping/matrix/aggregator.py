"""Aggregate classified observations at cell and pronunciation levels."""
from __future__ import annotations

from collections import defaultdict

from .models import (
    CellStatistics,
    ClassificationResult,
    MatrixDefinition,
    MatrixStatistics,
    PhonemeStatistics,
)


def aggregate_matrix(
    classification: ClassificationResult,
    matrix: MatrixDefinition,
    *,
    example_limit: int = 5,
) -> MatrixStatistics:
    """Aggregate occurrences, unique words, and IPA variants separately.

    Percentages use classified observations only. Unclassified observations are
    reported separately and never silently included in a cell denominator.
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
        if not any(
            item.observation.grapheme.casefold() == cell.grapheme.casefold()
            or "..." in cell.grapheme
            for _ in (0,)
        ):
            raise ValueError("Classified observation does not match its matrix cell")
        by_cell[(item.row, item.column)].append(item)

    total_occurrences = len(classification.classified)
    all_words = {
        item.observation.word.casefold()
        for item in classification.classified
    }
    all_variants = {
        (
            item.observation.word.casefold(),
            item.observation.variant_index,
            item.observation.ipa,
        )
        for item in classification.classified
    }
    total_unique_words = len(all_words)

    cell_statistics = []
    for row_index, row in enumerate(matrix.cells):
        for column_index, cell in enumerate(row):
            if cell is None:
                continue
            items = by_cell[(row_index, column_index)]
            words = {item.observation.word.casefold() for item in items}
            variants = {
                (
                    item.observation.word.casefold(),
                    item.observation.variant_index,
                    item.observation.ipa,
                )
                for item in items
            }
            p_count = sum(item.tier == "P" for item in items)
            u_count = sum(item.tier == "U" for item in items)

            by_phoneme = defaultdict(list)
            for item in items:
                by_phoneme[(item.observation.phoneme, item.tier)].append(item)

            phonemes = tuple(
                PhonemeStatistics(
                    phoneme=phoneme,
                    tier=tier,
                    occurrence_count=len(group),
                    unique_word_count=len({
                        item.observation.word.casefold() for item in group
                    }),
                )
                for (phoneme, tier), group in sorted(
                    by_phoneme.items(), key=lambda pair: (pair[0][1], pair[0][0])
                )
            )
            examples = tuple(sorted(
                {item.observation.word for item in items},
                key=str.casefold,
            )[:example_limit])
            occurrence_count = len(items)
            unique_word_count = len(words)

            cell_statistics.append(CellStatistics(
                row=row_index,
                column=column_index,
                cell_id=cell.id,
                grapheme=cell.grapheme,
                label=cell.label,
                tier_p_occurrence_count=p_count,
                tier_u_occurrence_count=u_count,
                occurrence_count=occurrence_count,
                unique_word_count=unique_word_count,
                pronunciation_variant_count=len(variants),
                occurrence_percentage=(
                    occurrence_count / total_occurrences * 100
                    if total_occurrences else 0.0
                ),
                unique_word_percentage=(
                    unique_word_count / total_unique_words * 100
                    if total_unique_words else 0.0
                ),
                phonemes=phonemes,
                examples=examples,
            ))

    return MatrixStatistics(
        cells=tuple(cell_statistics),
        total_occurrences=total_occurrences,
        total_unique_words=total_unique_words,
        total_pronunciation_variants=len(all_variants),
        unclassified_observation_count=len(classification.unclassified),
    )
