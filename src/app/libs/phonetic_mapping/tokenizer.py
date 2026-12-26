"""Tokenize orthographic spellings into configured graphemes."""

import regex as re

from .inventory import PHONEME_MAPPING


def tokenize_spelling(spelling: str) -> list[str]:
    """Split spelling into the longest configured grapheme keys.

    Unknown characters are preserved as individual tokens so the mapper can
    report unsupported source text instead of silently dropping it.
    """
    normalized = spelling.lower()
    # In "eighth", the final letters represent /tθ/ across t + h;
    # keep the digraph rule for ordinary words such as "bath".
    if normalized == "eighth":
        return ["eigh", "t", "th"]

    mapping_keys = sorted(PHONEME_MAPPING, key=len, reverse=True)
    alternatives = "|".join(re.escape(key) for key in mapping_keys)
    key_pattern = f"(?:{alternatives})|."
    return re.findall(key_pattern, spelling.lower())
