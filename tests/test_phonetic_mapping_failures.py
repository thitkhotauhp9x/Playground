"""Regression diagnostics for BrE IPA pairs that failed phonetic mapping.

Run with:
    poetry run pytest -vv -s tests/test_phonetic_mapping_failures.py

The cases are exact word/IPA pairs from workflow artifacts. Tests report the
first pipeline stage that prevents alignment and require every case to map.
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


# Exact input pairs retained from earlier failure artifact run #51935306264.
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

# Exact 32 word/IPA pairs classified as "No valid phonetic mapping" in
# workflow run #51939618186. Do not add words whose BrE IPA was "Not found".
FAILED_PAIRS.extend([
    ("ableism", "/ˈeɪbəlɪzəm/"),
    ("ageing", "/ˈeɪdʒɪŋ/"),
    ("apartheid", "/əˈpɑːtaɪt/"),
    ("being", "/ˈbiːɪŋ/"),
    ("ceiling", "/ˈsiːlɪŋ/"),
    ("counterfeit", "/ˈkaʊntəfɪt/"),
    ("counterweight", "/ˈkaʊntəweɪt/"),
    ("deification", "/ˌdeɪɪfɪˈkeɪʃn/"),
    ("deify", "/ˈdeɪɪfaɪ/"),
    ("deism", "/ˈdeɪɪzəm/"),
    ("deity", "/ˈdeɪəti/"),
    ("edelweiss", "/ˈeɪdlvaɪs/"),
    ("eiderdown", "/ˈaɪdədaʊn/"),
    ("eighth", "/eɪtθ/"),
    ("eisteddfod", "/aɪˈsteðvɒd/"),
    ("herein", "/ˌhɪərˈɪn/"),
    ("hereinafter", "/ˌhɪərɪnˈɑːftə(r)/"),
    ("meitnerium", "/maɪtˈnɪəriəm/"),
    ("outweigh", "/ˌaʊtˈweɪ/"),
    ("reimburse", "/ˌriːɪmˈbɜːs/"),
    ("reveille", "/rɪˈvæli/"),
    ("seismic", "/ˈsaɪzmɪk/"),
    ("seismograph", "/ˈsaɪzməɡrɑːf/"),
    ("seismology", "/saɪzˈmɒlədʒi/"),
    ("spontaneity", "/ˌspɒntəˈneɪəti/"),
    ("surfeit", "/ˈsɜːfɪt/"),
    ("surveillance", "/sɜːˈveɪləns/"),
    ("therein", "/ˌðeərˈɪn/"),
    ("veining", "/ˈveɪnɪŋ/"),
    ("weightlifting", "/ˈweɪtlɪftɪŋ/"),
    ("well-being", "/ˈwel biːɪŋ/"),
    ("wherein", "/weərˈɪn/"),
])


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
def test_known_ipa_mapping_is_successful(
    word: str, ipa: str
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

    # Regression expectation: each recorded BrE IPA pair must be alignable.
    assert map_phonetic(word, ipa) is not None


# Exact 15 word/BrE IPA pairs from workflow run #52031079121.
# Keep these separate from older failure batches so the artifact provenance
# and requested regression coverage remain explicit.
WORKFLOW_52031079121_FAILED_PAIRS = [
    ("amputee", "/ˌæmpjuˈtiː/"),
    ("birdseed", "/ˈbɜːdsiːd/"),
    ("entree", "/ˈɒntreɪ/"),
    ("examinee", "/ɪɡˌzæmɪˈniː/"),
    ("fenugreek", "/ˈfenjuɡriːk/"),
    ("needlework", "/ˈniːdlwɜːk/"),
    ("newsreel", "/ˈnjuːzriːl/"),
    ("refugee", "/ˌrefjuˈdʒiː/"),
    ("retiree", "/rɪˌtaɪəˈriː/"),
    ("shirtsleeve", "/ˈʃɜːtsliːv/"),
    ("soiree", "/ˈswɑːreɪ/"),
    ("thirteen", "/ˌθɜːˈtiːn/"),
    ("thirteenth", "/ˌθɜːˈtiːnθ/"),
    ("tureen", "/tjuˈriːn/"),
    ("workweek", "/ˈwɜːkwiːk/"),
]


@pytest.mark.parametrize(
    ("word", "ipa"),
    WORKFLOW_52031079121_FAILED_PAIRS,
    ids=[word for word, _ in WORKFLOW_52031079121_FAILED_PAIRS],
)
def test_workflow_52031079121_failed_pairs_are_mappable(
    word: str, ipa: str
) -> None:
    """Regression coverage for all 15 failures in the referenced Actions run."""
    result = map_phonetic(word, ipa)
    assert result is not None, f"Could not map {word!r} with BrE IPA {ipa!r}"
