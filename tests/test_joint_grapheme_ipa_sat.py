"""Tests for joint SAT spelling segmentation and IPA alignment."""

from app.libs.phonetic_mapping.mapper import map_phonetic
from app.libs.phonetic_mapping.segmentation import generate_joint_candidates


def test_candidate_generation_does_not_commit_to_greedy_spelling_tokens() -> None:
    candidates = generate_joint_candidates("newsreel", "njuːzriːl")
    spans = {(candidate.grapheme, candidate.phoneme) for candidate in candidates}

    assert ("e", "iː") in spans
    assert ("ew", "juː") in spans
    assert ("ee", "iː") in spans


def test_joint_sat_finds_multi_character_grapheme_segmentation() -> None:
    result = map_phonetic("newsreel", "/ˈnjuːzriːl/")

    assert result is not None
    assert "".join(grapheme for grapheme, _ in result) == "newsreel"
    assert "".join(phoneme for _, phoneme in result) == "njuːzriːl"
    assert ("ew", "juː") in result


def test_joint_sat_handles_script_g_in_ipa() -> None:
    result = map_phonetic("examinee", "/ɪɡˌzæmɪˈniː/")

    assert result is not None
    assert "".join(grapheme for grapheme, _ in result) == "examinee"
    assert "".join(phoneme for _, phoneme in result) == "ɪgzæmɪniː"
    assert ("x", "gz") in result


def test_joint_sat_handles_multigraph_and_loanword_vowel_variants() -> None:
    entree = map_phonetic("entree", "/ˈɒntreɪ/")
    soiree = map_phonetic("soiree", "/ˈswɑːreɪ/")

    assert entree is not None
    assert "".join(phoneme for _, phoneme in entree) == "ɒntreɪ"
    assert soiree is not None
    assert "".join(phoneme for _, phoneme in soiree) == "swɑːreɪ"
    assert ("oi", "wɑː") in soiree

def test_joint_sat_preserves_existing_single_character_mapping() -> None:
    assert map_phonetic("cat", "/kæt/") == [
        ("c", "k"),
        ("a", "æ"),
        ("t", "t"),
    ]


def test_joint_sat_returns_none_when_no_complete_path_exists() -> None:
    assert map_phonetic("newsreel", "/ˈnjuːzriːx/") is None
