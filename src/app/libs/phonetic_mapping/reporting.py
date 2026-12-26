"""Formatting and aggregation helpers for phonetic mapping reports."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Sequence
from dataclasses import dataclass
from typing import TYPE_CHECKING

import regex as re

if TYPE_CHECKING:
    from .processor import MappingResult


@dataclass(frozen=True, slots=True)
class PronunciationGroup:
    """Words sharing the same matched spelling and IPA realization."""

    spelling: str
    ipa: str
    words: tuple[str, ...]
    example: str
    example_ipa: str
    variants: tuple[tuple[str, tuple[str, ...]], ...]


@dataclass(frozen=True, slots=True)
class UnclassifiedWord:
    """A matched word that cannot be assigned to a pronunciation group."""

    word: str
    reason: str
    ipa: str = ""


def format_mapping(
    mapping_result: Sequence[tuple[str, str]] | None,
) -> str:
    """Format grapheme-to-phoneme pairs for a single CSV cell."""
    if mapping_result is None:
        return "No valid phonetic mapping"
    if not mapping_result:
        return "Empty mapping"
    return "; ".join(
        f"{grapheme} → {phoneme if phoneme else '∅ (silent)'}"
        for grapheme, phoneme in mapping_result
    )


def _matched_pronunciation(
    word: str,
    alignment: Sequence[tuple[str, str]],
    pattern: re.Pattern[str],
) -> tuple[str, str] | None:
    """Return the leftmost matched spelling and its aligned IPA segment."""
    match = next((item for item in pattern.finditer(word) if item.end() > item.start()), None)
    if match is None:
        return None

    start, end = match.span()
    cursor = 0
    phonemes: list[str] = []
    boundaries = {0}
    grapheme_spans: list[tuple[int, int, str]] = []
    for grapheme, phoneme in alignment:
        grapheme_start = cursor
        cursor += len(grapheme)
        boundaries.add(cursor)
        grapheme_spans.append((grapheme_start, cursor, phoneme))

    # A partial match inside a multi-letter grapheme has no independent IPA.
    if start not in boundaries or end not in boundaries:
        return None

    for grapheme_start, grapheme_end, phoneme in grapheme_spans:
        if grapheme_start >= start and grapheme_end <= end:
            phonemes.append(phoneme)

    ipa = "".join(phonemes)
    if not ipa:
        return None
    return match.group(0).casefold(), ipa


def build_pronunciation_distribution(
    regex: str,
    results: Sequence[MappingResult],
) -> tuple[int, int, tuple[PronunciationGroup, ...], tuple[UnclassifiedWord, ...]]:
    """Aggregate each matched word once, using its actual aligned BrE IPA.

    Oxford's first BrE pronunciation is the deterministic primary variant;
    remaining variants are retained for transparency but do not add counts.
    For patterns matching more than once in a word, the leftmost non-empty
    match is the primary occurrence.
    """
    pattern = re.compile(regex, re.IGNORECASE)
    buckets: dict[tuple[str, str], list[MappingResult]] = defaultdict(list)
    unclassified: list[UnclassifiedWord] = []
    with_ipa = 0

    for result in results:
        variants = result.phonetic_variants or ((result.phonetic,) if result.phonetic not in ("", "Not found", "Lookup error") else ())
        if not variants:
            reason = result.error or "BrE IPA unavailable"
            unclassified.append(UnclassifiedWord(result.word, reason))
            continue
        with_ipa += 1
        if not result.phonetic_alignment:
            unclassified.append(UnclassifiedWord(result.word, "BrE IPA available, but grapheme–IPA alignment unavailable", variants[0]))
            continue
        matched = _matched_pronunciation(result.word, result.phonetic_alignment, pattern)
        if matched is None:
            unclassified.append(UnclassifiedWord(result.word, "No non-empty regex match could be aligned to IPA", variants[0]))
            continue
        spelling, ipa = matched
        buckets[(spelling, ipa)].append(result)

    groups: list[PronunciationGroup] = []
    for (spelling, ipa), words in buckets.items():
        first = words[0]
        variants = tuple(
            (item.word, item.phonetic_variants or (item.phonetic,))
            for item in words
        )
        groups.append(
            PronunciationGroup(
                spelling=spelling,
                ipa=ipa,
                words=tuple(item.word for item in words),
                example=first.word,
                example_ipa=ipa,
                variants=variants,
            )
        )
    groups.sort(key=lambda item: (-len(item.words), item.spelling, item.ipa))
    return len(results), with_ipa, tuple(groups), tuple(unclassified)


def render_pronunciation_report(
    regex: str,
    results: Sequence[MappingResult],
) -> str:
    """Render a self-contained Markdown pronunciation distribution report."""
    total, with_ipa, groups, unclassified = build_pronunciation_distribution(regex, results)
    coverage = (with_ipa / total * 100) if total else 0.0
    lines = [
        "# Pronunciation distribution report",
        "",
        f"- **Regex:** `{regex}`",
        f"- **Total matched words:** {total}",
        f"- **Words with BrE IPA:** {with_ipa}",
        f"- **Words without usable IPA / not classifiable:** {len(unclassified)}",
        f"- **IPA coverage:** {coverage:.2f}%",
        "",
        "## Pronunciation groups",
        "",
        "| Pronunciation group | BrE IPA | Word count | % of words with IPA | % of all regex matches | Example |",
        "|---|---:|---:|---:|---:|---|",
    ]
    for group in groups:
        count = len(group.words)
        ipa_percent = count / with_ipa * 100 if with_ipa else 0.0
        total_percent = count / total * 100 if total else 0.0
        lines.append(
            f"| `{group.spelling}` | /{group.ipa}/ | {count} | "
            f"{ipa_percent:.2f}% | {total_percent:.2f}% | "
            f"{group.example} (/{group.example_ipa}/) |"
        )

    lines.extend(["", "## Words by pronunciation group", ""])
    for group in groups:
        lines.extend([
            f"### `{group.spelling}` — /{group.ipa}/ ({len(group.words)} words)",
            "",
        ])
        for word, variants in group.variants:
            rendered_variants = ", ".join(f"/{variant}/" for variant in variants)
            lines.append(f"- **{word}** — {rendered_variants}")
        lines.append("")

    lines.extend(["## Unclassified words", ""])
    if unclassified:
        for item in unclassified:
            ipa_text = f" — /{item.ipa}/" if item.ipa else ""
            lines.append(f"- **{item.word}**{ipa_text}: {item.reason}")
    else:
        lines.append("None.")
    lines.extend([
        "",
        "## Method and counting policy",
        "",
        "- Classification uses the BrE IPA returned by Oxford and the grapheme-to-IPA alignment; spelling alone is not used to infer pronunciation.",
        "- Each matched word is counted once. If the regex matches multiple non-empty spans in one word, the leftmost match is the primary occurrence.",
        "- When Oxford returns multiple BrE pronunciations, the first listed variant is the primary variant for grouping; all returned variants are shown in the word lists and do not create extra counts.",
        "- **% of words with IPA** = group word count / words with BrE IPA × 100.",
        "- **% of all regex matches** = group word count / total regex matches × 100.",
        "- IPA coverage = words with BrE IPA / total regex matches × 100. Words with IPA but no usable alignment remain visible under Unclassified words.",
        "",
    ])
    return "\n".join(lines)
