"""Formatting helpers for phonetic mapping reports."""

from collections.abc import Sequence


def format_mapping(
    mapping_result: Sequence[tuple[str, str]] | None,
) -> str:
    """Format grapheme-to-phoneme pairs for a compact Markdown table cell."""
    if mapping_result is None:
        return "No valid phonetic mapping"

    if not mapping_result:
        return "Empty mapping"

    return "; ".join(
        f"{grapheme} → {phoneme if phoneme else '∅ (silent)'}"
        for grapheme, phoneme in mapping_result
    )
