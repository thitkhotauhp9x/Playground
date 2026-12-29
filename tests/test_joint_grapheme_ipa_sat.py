"""Tests for joint SAT spelling segmentation and IPA alignment."""

from app.libs.phonetic_mapping.mapper import map_phonetic
from app.libs.phonetic_mapping.phonemes import normalize_ipa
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


def test_normalize_ipa_omits_oxford_optional_r_for_non_rhotic_brE() -> None:
    assert normalize_ipa("/ˈeɪkə(r)/") == "eɪkə"


# Exact BrE word/IPA pairs from workflow run #52495597542.
# These cover the missing /jə/ value for u, /z/ for x, and Oxford's
# parenthesized optional /r/ notation.
RECENT_ALIGNMENT_FAILURES = [
    ("accumulate", "/əˈkjuːmjəleɪt/"),
    ("accumulation", "/əˌkjuːmjəˈleɪʃn/"),
    ("accuracy", "/ˈækjərəsi/"),
    ("accurately", "/ˈækjərətli/"),
    ("acre", "/ˈeɪkə(r)/"),
    ("ambulance", "/ˈæmbjələns/"),
    ("anxiety", "/æŋˈzaɪəti/"),
]


def test_recent_alignment_failures_are_mappable() -> None:
    for word, ipa in RECENT_ALIGNMENT_FAILURES:
        result = map_phonetic(word, ipa)
        assert result is not None, f"Could not align {word!r} with {ipa!r}"
        assert "".join(grapheme for grapheme, _ in result) == word
        assert "".join(phoneme for _, phoneme in result) == normalize_ipa(ipa)
