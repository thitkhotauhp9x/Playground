from app.libs.phonetic_mapping.matrix import extract_observations



def test_extracts_all_repeated_matches_as_occurrences() -> None:
    result = extract_observations(
        "banana", "bəˈnɑːnə",
        (("b", "b"), ("a", "ə"), ("n", "n"), ("a", "ɑː"),
         ("n", "n"), ("a", "ə")),
        "a",
    )
    assert [item.grapheme_start for item in result.observations] == [1, 3, 5]
    assert [item.phoneme for item in result.observations] == ["ə", "ɑː", "ə"]
    assert not result.issues



def test_preserves_source_ipa_and_assigns_stress_to_vowel_span() -> None:
    result = extract_observations(
        "banana", "bəˈnɑːnə",
        (("b", "b"), ("a", "ə"), ("n", "n"), ("a", "ɑː"),
         ("n", "n"), ("a", "ə")),
        "a",
    )
    assert [item.stress for item in result.observations] == [
        "unstressed", "primary", "unstressed"
    ]
    assert result.observations[1].ipa == "bəˈnɑːnə"



def test_keeps_each_ipa_variant_separate() -> None:
    result = extract_observations(
        "book", "bʊk", (("b", "b"), ("oo", "ʊ"), ("k", "k")), "oo",
        variant_index=1,
    )
    assert result.observations[0].variant_index == 1
    assert result.observations[0].phoneme == "ʊ"



def test_rejects_partial_match_inside_multigraph() -> None:
    result = extract_observations(
        "book", "bʊk", (("b", "b"), ("oo", "ʊ"), ("k", "k")), "o",
    )
    assert result.observations == ()
    assert len(result.issues) == 2
    assert [(issue.start, issue.end) for issue in result.issues] == [(1, 2), (2, 3)]
    assert all("complete grapheme boundaries" in issue.reason for issue in result.issues)



def test_reports_alignment_coverage_mismatch() -> None:
    result = extract_observations("cat", "kæt", (("c", "k"), ("a", "æ")), "a")
    assert result.observations == ()
    assert result.issues[0].reason == "Alignment does not cover the spelling"


def test_consonant_alignment_does_not_claim_unstressed_vowel() -> None:
    result = extract_observations("b", "b", (("b", "b"),), "b")

    assert result.observations[0].stress == "unknown"
