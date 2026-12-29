"""Classify aligned observations against an explicitly defined 6 × 9 matrix."""
from __future__ import annotations

from typing import Literal

from .models import (
    ClassificationResult,
    ClassifiedObservation,
    MatrixDefinition,
    MatrixObservation,
    UnclassifiedObservation,
)



def classify_observations(
    observations: tuple[MatrixObservation, ...],
    matrix: MatrixDefinition,
) -> ClassificationResult:
    """Assign observations by exact grapheme–phoneme pair.

    No fallback, fuzzy match, or inference is applied. Unmatched observations
    remain visible in the result with a reason.
    """
    lookup: dict[tuple[str, str], tuple[int, int, Literal["P", "U"]]] = {}
    for row_index, row in enumerate(matrix.cells):
        for column_index, cell in enumerate(row):
            if cell is not None:
                lookup[(cell.grapheme.casefold(), cell.phoneme)] = (
                    row_index, column_index, cell.tier
                )

    classified: list[ClassifiedObservation] = []
    unclassified: list[UnclassifiedObservation] = []
    for observation in observations:
        key = (observation.grapheme.casefold(), observation.phoneme)
        location = lookup.get(key)
        if location is None:
            unclassified.append(UnclassifiedObservation(
                observation,
                f"No exact matrix cell for {observation.grapheme!r} → {observation.phoneme!r}",
            ))
            continue
        row, column, tier = location
        classified.append(ClassifiedObservation(
            observation=observation, row=row, column=column, tier=tier
        ))

    return ClassificationResult(tuple(classified), tuple(unclassified))