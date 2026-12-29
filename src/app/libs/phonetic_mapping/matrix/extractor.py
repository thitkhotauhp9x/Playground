"""Extract every complete regex-matched grapheme span from an alignment."""
from __future__ import annotations

from collections.abc import Sequence
import regex as re

from .models import ExtractionIssue, ExtractionResult, MatrixObservation, Stress

# Used only to attach stress markers to aligned vowel spans; this is not a syllabifier.
_VOWEL = re.compile(
    r"iː|ɑː|uː|ɔː|ɜː|eɪ|əʊ|aɪ|ɔɪ|aʊ|ɪə|eə|ʊə|"
    r"i|ɪ|ʌ|æ|ʊ|u|ɒ|e|ə|ɔ|a"
)


def _normalize_with_stress(ipa: str) -> tuple[str, tuple[tuple[int, str], ...]]:
    """Mirror normalize_ipa while retaining stress-marker offsets.

    Oxford parenthesized material is optional (for example, the /r/ in
    /ə(r)/). Remove the complete optional segment before calculating offsets,
    exactly as normalize_ipa does for the mapper.
    """
    source = re.sub(r"\([^()]*\)", "", ipa.lower().replace("ɡ", "g"))
    normalized: list[str] = []
    markers: list[tuple[int, str]] = []
    for char in source:
        if char == "ˈ":
            markers.append((len(normalized), "primary"))
        elif char == "ˌ":
            markers.append((len(normalized), "secondary"))
        elif char in "/[] ":
            continue
        else:
            normalized.append(char)
    return "".join(normalized), tuple(markers)


def _stress_for_span(
    ipa_start: int,
    phoneme: str,
    markers: tuple[tuple[int, str], ...],
    all_nuclei: tuple[int, ...],
) -> Stress:
    """Return stress only when a marker targets a nucleus inside this span."""
    if not tuple(_VOWEL.finditer(phoneme)):
        return "unknown"
    applicable = []
    for marker_offset, level in markers:
        next_nucleus = next(
            (nucleus for nucleus in all_nuclei if nucleus >= marker_offset), None
        )
        if next_nucleus is not None and ipa_start <= next_nucleus < ipa_start + len(phoneme):
            applicable.append(level)
    if "primary" in applicable:
        return "primary"
    if "secondary" in applicable:
        return "secondary"
    return "unstressed"


def extract_observations(
    word: str,
    ipa: str,
    alignment: Sequence[tuple[str, str]],
    pattern: str,
    *,
    variant_index: int = 0,
) -> ExtractionResult:
    """Extract all regex occurrences aligned to complete grapheme boundaries.

    Repeated matches remain separate observations. A match cutting through a
    multi-character grapheme is reported rather than partially mapped.
    """
    spelling = word.lower()
    normalized_ipa, stress_markers = _normalize_with_stress(ipa)
    compiled = re.compile(pattern, re.IGNORECASE)

    spans: list[tuple[int, int, int, int, str, str]] = []
    spelling_cursor = 0
    ipa_cursor = 0
    for grapheme, phoneme in alignment:
        spelling_start, ipa_start = spelling_cursor, ipa_cursor
        spelling_cursor += len(grapheme)
        ipa_cursor += len(phoneme)
        spans.append((spelling_start, spelling_cursor, ipa_start, ipa_cursor, grapheme, phoneme))

    if spelling_cursor != len(spelling):
        return ExtractionResult((), (
            ExtractionIssue(
                word, 0, len(spelling), "Alignment does not cover the spelling",
                variant_index=variant_index,
                ipa=ipa,
                grapheme=spelling,
                alignment_segments=tuple(alignment),
            ),
        ))
    if ipa_cursor != len(normalized_ipa):
        return ExtractionResult((), (
            ExtractionIssue(
                word, 0, len(spelling), "Alignment does not cover normalized IPA",
                variant_index=variant_index,
                ipa=ipa,
                grapheme=spelling,
                alignment_segments=tuple(alignment),
            ),
        ))

    all_nuclei = tuple(match.start() for match in _VOWEL.finditer(normalized_ipa))
    observations: list[MatrixObservation] = []
    issues: list[ExtractionIssue] = []
    matches = [match for match in compiled.finditer(spelling) if match.end() > match.start()]

    for occurrence_index, match in enumerate(matches):
        start, end = match.span()
        covered = [span for span in spans if span[0] >= start and span[1] <= end]
        if (
            not covered
            or covered[0][0] != start
            or covered[-1][1] != end
            or any(left[1] != right[0] for left, right in zip(covered, covered[1:]))
        ):
            # The letter u in qu belongs to the consonant grapheme "qu", not
            # to a following vowel-pattern match such as "ui" or "ua".
            overlaps_qu = any(
                span[4].casefold() == "qu"
                and span[0] < end
                and span[1] > start
                for span in spans
            )
            if overlaps_qu:
                continue
            issues.append(ExtractionIssue(
                word, start, end,
                "Regex match does not align to complete grapheme boundaries",
                variant_index=variant_index,
                ipa=ipa,
                grapheme=spelling[start:end],
                alignment_segments=tuple(alignment),
                matched_segments=tuple(
                    (span[4], span[5])
                    for span in spans
                    if span[0] < end and span[1] > start
                ),
            ))
            continue

        ipa_start, ipa_end = covered[0][2], covered[-1][3]
        phoneme = "".join(span[5] for span in covered)
        if not phoneme:
            issues.append(ExtractionIssue(
                word,
                start,
                end,
                "Matched grapheme is silent",
                variant_index=variant_index,
                ipa=ipa,
                grapheme=spelling[start:end],
                alignment_segments=tuple(alignment),
                matched_segments=tuple((span[4], span[5]) for span in covered),
            ))
            continue

        observations.append(MatrixObservation(
            word=word,
            ipa=ipa,
            grapheme=spelling[start:end],
            phoneme=phoneme,
            grapheme_start=start,
            grapheme_end=end,
            ipa_start=ipa_start,
            ipa_end=ipa_end,
            occurrence_index=occurrence_index,
            variant_index=variant_index,
            stress=_stress_for_span(
                ipa_start,
                normalized_ipa[ipa_start:ipa_end],
                stress_markers,
                all_nuclei,
            ),
            has_silent_final_e=any(
                span[0] == len(spelling) - 1
                and span[1] == len(spelling)
                and span[4].casefold() == "e"
                and not span[5]
                for span in spans
            ),
        ))
    return ExtractionResult(tuple(observations), tuple(issues))
