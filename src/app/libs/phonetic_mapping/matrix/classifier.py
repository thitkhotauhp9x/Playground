"""Classify observations against source-backed GB/US IPA rules."""
from __future__ import annotations

import re
from typing import Literal

from .models import (
    ClassificationResult,
    ClassifiedObservation,
    MatrixDefinition,
    MatrixObservation,
    UnclassifiedObservation,
)

Dialect = Literal["GB", "US"]


def _normalize_ipa(value: str) -> str:
    """Normalize notation-only differences while retaining IPA distinctions."""
    value = value.lower().replace("ɡ", "g")
    return "".join(
        char for char in value
        if char not in "/[]()ˈˌ .,·"
    )


def _ipa_options(label: str, dialect: Dialect) -> tuple[str, ...]:
    """Extract IPA alternatives for the requested dialect from a source label."""
    matches = list(re.finditer(r"/([^/]+)/", label))
    if not matches:
        return ()

    us_marker = label.find("(US)")
    gb_marker = label.find("(GB)")
    if dialect == "GB" and us_marker >= 0:
        selected = [match for match in matches if match.end() <= us_marker]
    elif dialect == "US" and us_marker >= 0:
        selected = [match for match in matches if match.start() > us_marker]
    elif dialect == "GB" and gb_marker >= 0:
        selected = [match for match in matches if match.end() <= gb_marker]
    elif dialect == "US" and gb_marker >= 0:
        # A GB-only label does not define a US-specific alternative.
        selected = []
    else:
        selected = matches

    options: list[str] = []
    for match in selected:
        for alternative in match.group(1).split(","):
            normalized = _normalize_ipa(alternative)
            if normalized and normalized not in options:
                options.append(normalized)
    return tuple(options)


def _matches_grapheme(
    observation: MatrixObservation,
    matrix_grapheme: str,
) -> bool:
    grapheme = observation.grapheme.casefold()
    pattern = matrix_grapheme.casefold()
    if pattern == grapheme:
        return True

    # Split digraphs (a...e, e...e, i...e, o...e, u...e) map
    # the first vowel letter; the final e is a contextual marker.
    if "..." in pattern:
        first, final = pattern.split("...", maxsplit=1)
        return (
            grapheme == first
            and observation.grapheme_start < len(observation.word) - 1
            and observation.word.casefold().endswith(final)
        )
    return False


def classify_observations(
    observations: tuple[MatrixObservation, ...],
    matrix: MatrixDefinition,
    *,
    dialect: Dialect = "GB",
) -> ClassificationResult:
    """Assign observations to an exact grapheme + source IPA tier.

    No fuzzy phonetic matching is used. Split digraph cells are recognized by
    the aligned first vowel plus the final silent-e context in the word.
    """
    if dialect not in ("GB", "US"):
        raise ValueError("dialect must be 'GB' or 'US'")

    classified: list[ClassifiedObservation] = []
    unclassified: list[UnclassifiedObservation] = []

    for observation in observations:
        matches: list[tuple[int, int, Literal["P", "U"], str]] = []
        for row_index, row in enumerate(matrix.cells):
            for column_index, cell in enumerate(row):
                if cell is None or not _matches_grapheme(observation, cell.grapheme):
                    continue
                observed_ipa = _normalize_ipa(observation.phoneme)
                for tier, rules in (("P", cell.tier_p), ("U", cell.tier_u)):
                    for rule in rules:
                        if observed_ipa in _ipa_options(rule, dialect):
                            matches.append((row_index, column_index, tier, rule))

        if len(matches) == 1:
            row, column, tier, rule = matches[0]
            classified.append(ClassifiedObservation(
                observation=observation,
                row=row,
                column=column,
                tier=tier,
                matched_rule=rule,
            ))
        elif not matches:
            unclassified.append(UnclassifiedObservation(
                observation,
                f"No {dialect} source rule for {observation.grapheme!r} → {observation.phoneme!r}",
            ))
        else:
            unclassified.append(UnclassifiedObservation(
                observation,
                "Ambiguous source match: more than one matrix rule accepts this observation",
            ))

    return ClassificationResult(tuple(classified), tuple(unclassified))
