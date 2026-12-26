import pytest

from app.libs.phonetic_mapping.main import map_phonetic


@pytest.mark.parametrize(
    ("word", "phonetic", "expected"),
    [
        ("abdominal", "æbˈdɒmɪnəl", "æbdɒmɪnəl"),
        ("bath", "/bɑːθ/", "bɑːθ"),
        ("cat", "[kæt]", "kæt"),
    ],
)
def test_map_phonetic(
    word: str,
    phonetic: str,
    expected: str,
) -> None:
    result = map_phonetic(word, phonetic)

    assert result is not None
    assert "".join(grapheme for grapheme, _ in result) == word
    assert "".join(phoneme for _, phoneme in result) == expected


def test_map_phonetic_returns_none_when_no_alignment_exists() -> None:
    assert map_phonetic("cat", "dɒg") is None


def test_map_phonetic_raises_for_unsupported_grapheme() -> None:
    with pytest.raises(ValueError, match="No phoneme candidates configured"):
        map_phonetic("q", "k")
