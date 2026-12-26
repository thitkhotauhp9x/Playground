import pytest

from app.libs.phonetic_mapping import map_phonetic


@pytest.mark.parametrize(
    ("word", "phonetic"),
    [("abdominal", "æbˈdɒmɪnəl")],
)
def test_map_phonetic(word: str, phonetic: str) -> None:
    result = map_phonetic(word, phonetic)

    assert result is not None
    assert "".join(letter for letter, _ in result) == word
    assert "".join(phoneme for _, phoneme in result) == "æbdɒmɪnəl"
