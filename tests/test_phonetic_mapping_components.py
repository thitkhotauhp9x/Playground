from app.libs.phonetic_mapping.candidates import generate_candidates
from app.libs.phonetic_mapping.constraints import build_constraints
from app.libs.phonetic_mapping.inventory import PHONEME_MAPPING
from app.libs.phonetic_mapping.phonemes import (
    get_phonemes,
    normalize_ipa,
    tokenize_ipa,
)
from app.libs.phonetic_mapping.solver import solve_constraints
from app.libs.phonetic_mapping.tokenizer import tokenize_spelling


def test_tokenize_spelling_prefers_longest_grapheme() -> None:
    assert tokenize_spelling("queen") == ["qu", "e", "e", "n"]
    assert tokenize_spelling("bath") == ["b", "a", "t", "h"]


def test_normalize_and_tokenize_ipa() -> None:
    assert normalize_ipa("/Tʃeɪn/") == "tʃeɪn"
    assert tokenize_ipa("/tʃeɪn/") == ["tʃ", "eɪ", "n"]


def test_get_phonemes_preserves_legacy_case_sensitive_behavior() -> None:
    assert get_phonemes("T") == []
    assert get_phonemes("t") == ["t"]
    assert get_phonemes("/tʃeɪn/") == ["tʃ", "eɪ", "n"]


def test_tokenize_ipa_normalizes_uppercase_input() -> None:
    assert tokenize_ipa("/Tʃeɪn/") == ["tʃ", "eɪ", "n"]


def test_generate_candidates_records_target_spans() -> None:
    candidates = generate_candidates(["t"], "θ")
    assert len(candidates) == 1
    assert any(
        (candidate.grapheme, candidate.phoneme, candidate.start, candidate.end)
        == ("t", "θ", 0, 1)
        for candidate in candidates[0]
    )


def test_generate_candidates_supports_voiced_dental_fricative_for_d() -> None:
    candidates = generate_candidates(["d"], "ð")
    assert len(candidates) == 1
    assert any(
        (candidate.grapheme, candidate.phoneme) == ("d", "ð")
        for candidate in candidates[0]
    )


def test_generate_candidates_preserves_legacy_error_message() -> None:
    import pytest

    with pytest.raises(
        ValueError,
        match=r"No phoneme candidates configured for letter 'q'",
    ):
        generate_candidates(["q"], "k")


def test_constraints_are_satisfiable_for_valid_alignment() -> None:
    candidates = generate_candidates(["b", "a", "t", "h"], "bɑːθ")
    constraints = build_constraints(candidates, len("bɑːθ"))

    assert solve_constraints(constraints) is not False


def test_inventory_exposes_multigraph_rules() -> None:
    assert "th" not in PHONEME_MAPPING
    assert PHONEME_MAPPING["t"][:3] == ["t", "θ", "ð"]
    assert "dd" not in PHONEME_MAPPING
    assert "ð" in PHONEME_MAPPING["d"]
    assert PHONEME_MAPPING["qu"] == ["kw"]
    assert "t" in PHONEME_MAPPING["g"]
    assert "əl" in PHONEME_MAPPING["l"]
    assert "əm" in PHONEME_MAPPING["m"]
    assert "sə" not in PHONEME_MAPPING["s"]


def test_inventory_includes_additional_user_requested_vowel_mappings() -> None:
    assert "ju" in PHONEME_MAPPING["u"]
    assert "ɜː" in PHONEME_MAPPING["i"]
    assert "aɪə" in PHONEME_MAPPING["i"]
    assert "ɜː" in PHONEME_MAPPING["o"]
    assert "ɒ" in PHONEME_MAPPING["e"]
