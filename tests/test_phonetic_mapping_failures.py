"""Regression diagnostics for BrE IPA pairs that failed mapping in run #51935306264.

Run with:
    poetry run pytest -vv -s tests/test_phonetic_mapping_failures.py

These tests intentionally preserve the current failure and report the first
pipeline stage that prevents alignment. They do not invent expected mappings.
"""
from __future__ import annotations

from dataclasses import dataclass

import pytest

from app.libs.phonetic_mapping.candidates import generate_candidates
from app.libs.phonetic_mapping.constraints import build_constraints
from app.libs.phonetic_mapping.mapper import map_phonetic
from app.libs.phonetic_mapping.phonemes import normalize_ipa, tokenize_ipa
from app.libs.phonetic_mapping.solver import solve_constraints
from app.libs.phonetic_mapping.tokenizer import tokenize_spelling


@dataclass(frozen=True)
class Diagnostic:
    word: str
    ipa: str
    stage: str
    detail: str
    graphemes: tuple[str, ...]
    normalized_ipa: str
    ipa_tokens: tuple[str, ...]
    candidate_counts: tuple[int, ...]


# Exact input pairs from artifact phonetic-mapping-reports, workflow run
# 51935306264. Keep these as observed source data, not inferred pronunciations.
FAILED_PAIRS = [
    ("aerodynamic", "/ˌeərəʊdaɪˈnæmɪk/"),
    ("aerodynamics", "/ˌeərəʊdaɪˈnæmɪks/"),
    ("aerofoil", "/ˈeərəfɔɪl/"),
    ("aestheticism", "/iːsˈθetɪsɪzəm/"),
    ("aetiology", "/ˌiːtiˈɒlədʒi/"),
    ("caesarean", "/sɪˈzeəriən/"),
    ("caesura", "/siˈzjʊərə/"),
    ("hyaena", "/haɪˈiːnə/"),
    ("maestro", "/ˈmaɪstrəʊ/"),
    ("paella", "/paɪˈelə/"),
]


def diagnose(word: str, ipa: str) -> Diagnostic:
    normalized = normalize_ipa(ipa)
    ipa_tokens = tuple(tokenize_ipa(ipa))
    graphemes: tuple[str, ...] = ()
    candidate_counts: tuple[int, ...] = ()

    # First gate: every normalized IPA symbol must be consumed by the tokenizer.
    if "".join(ipa_tokens) != normalized:
        return Diagnostic(
            word, ipa, "ipa-tokenization-loss",
            f"normalized={normalized!r}; tokenized={''.join(ipa_tokens)!r}; "
            f"unconsumed={normalized!r}",
            graphemes, normalized, ipa_tokens, candidate_counts,
        )

    try:
        graphemes = tuple(tokenize_spelling(word))
        candidates = generate_candidates(list(graphemes), "".join(ipa_tokens))
    except ValueError as error:
        return Diagnostic(
            word, ipa, "unsupported-grapheme", str(error),
            graphemes, normalized, ipa_tokens, candidate_counts,
        )

    candidate_counts = tuple(len(group) for group in candidates)
    empty = [
        grapheme for grapheme, group in zip(graphemes, candidates, strict=True)
        if not group
    ]
    if empty:
        return Diagnostic(
            word, ipa, "no-candidate-for-grapheme",
            f"graphemes_without_candidate={empty!r}",
            graphemes, normalized, ipa_tokens, candidate_counts,
        )

    constraints = build_constraints(candidates, len("".join(ipa_tokens)))
    solution = solve_constraints(constraints)
    if solution is False:
        return Diagnostic(
            word, ipa, "constraints-unsatisfiable",
            "Every grapheme has candidates, but boundary/adjacency constraints "
            "have no joint solution.",
            graphemes, normalized, ipa_tokens, candidate_counts,
        )

    result = map_phonetic(word, ipa)
    if result is None:
        return Diagnostic(
            word, ipa, "post-solver-or-selection",
            "SAT found a solution, but map_phonetic returned None.",
            graphemes, normalized, ipa_tokens, candidate_counts,
        )

    return Diagnostic(
        word, ipa, "failure-not-reproduced",
        f"Current mapper returned {result!r}",
        graphemes, normalized, ipa_tokens, candidate_counts,
    )


@pytest.mark.parametrize(("word", "ipa"), FAILED_PAIRS, ids=[p[0] for p in FAILED_PAIRS])
def test_known_ipa_mapping_failure_is_reproduced_and_localized(
    word: str, ipa: str, capsys: pytest.CaptureFixture[str]
) -> None:
    diagnostic = diagnose(word, ipa)
    print(
        "\n"
        f"WORD: {diagnostic.word}\n"
        f"IPA: {diagnostic.ipa}\n"
        f"FIRST_FAILING_STAGE: {diagnostic.stage}\n"
        f"DETAIL: {diagnostic.detail}\n"
        f"GRAPHEMES: {diagnostic.graphemes}\n"
        f"NORMALIZED_IPA: {diagnostic.normalized_ipa}\n"
        f"IPA_TOKENS: {diagnostic.ipa_tokens}\n"
        f"CANDIDATE_COUNTS_PER_GRAPHEME: {diagnostic.candidate_counts}\n"
    )

    # The workflow artifact recorded these pairs as unmappable. If a future
    # implementation starts mapping one, this test asks for review of its
    # expected alignment rather than silently accepting the change.
    assert diagnostic.stage != "failure-not-reproduced", diagnostic
    assert diagnostic.stage in {
        "ipa-tokenization-loss",
        "unsupported-grapheme",
        "no-candidate-for-grapheme",
        "constraints-unsatisfiable",
        "post-solver-or-selection",
    }, diagnostic
    assert map_phonetic(word, ipa) is None


@pytest.mark.parametrize(("word", "ipa"), FAILED_PAIRS, ids=[p[0] for p in FAILED_PAIRS])
def test_diagnostic_inputs_are_not_silently_truncated(
    word: str, ipa: str
) -> None:
    """A focused assertion that exposes tokenizer loss independently."""
    normalized = normalize_ipa(ipa)
    tokens = tokenize_ipa(ipa)
    assert "".join(tokens) == normalized, (
        f"{word}: IPA tokenizer dropped symbols: "
        f"normalized={normalized!r}, tokens={tokens!r}"
    )
