from app.libs.phonetic_mapping.reporting import format_mapping


def test_format_mapping_renders_grapheme_phoneme_pairs() -> None:
    assert format_mapping([("c", "k"), ("a", "æ"), ("t", "t")]) == (
        "c → k; a → æ; t → t"
    )


def test_format_mapping_marks_silent_graphemes() -> None:
    assert format_mapping([("k", "k"), ("e", "")]) == "k → k; e → ∅ (silent)"


def test_format_mapping_handles_missing_alignment() -> None:
    assert format_mapping(None) == "No valid phonetic mapping"


def test_format_mapping_handles_empty_alignment() -> None:
    assert format_mapping([]) == "Empty mapping"
