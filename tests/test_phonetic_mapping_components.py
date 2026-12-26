from app.libs.phonetic_mapping.candidates import generate_candidates
from app.libs.phonetic_mapping.constraints import build_constraints
from app.libs.phonetic_mapping.inventory import PHONEME_MAPPING
from app.libs.phonetic_mapping.phonemes import normalize_ipa, tokenize_ipa
from app.libs.phonetic_mapping.solver import solve_constraints
from app.libs.phonetic_mapping.tokenizer import tokenize_spelling


def test_tokenize_spelling_prefers_longest_grapheme() -> None:
    assert tokenize_spelling("queen") == ["qu", "e", "e", "n"]
    assert tokenize_spelling("bath") == ["b", "a", "th"]


def test_normalize_and_tokenize_ipa() -> None:
    assert normalize_ipa("/Tʃeɪn/") == "tʃeɪn"
    assert tokenize_ipa("/tʃeɪn/") == ["tʃ", "eɪ", "n"]


def test_generate_candidates_records_target_spans() -> None:
    candidates = generate_candidates(["th"], "θ")
    assert len(candidates) == 1
    assert [
        (candidate.grapheme, candidate.phoneme, candidate.start, candidate.end)
        for candidate in candidates[0]
    ] == [("th", "θ", 0, 1)]


def test_constraints_are_satisfiable_for_valid_alignment() -> None:
    candidates = generate_candidates(["b", "a", "th"], "bɑːθ")
    constraints = build_constraints(candidates, len("bɑːθ"))

    assert solve_constraints(constraints) is not False


def test_inventory_exposes_multigraph_rules() -> None:
    assert PHONEME_MAPPING["th"] == ["θ", "ð"]
    assert PHONEME_MAPPING["qu"] == ["kw"]
