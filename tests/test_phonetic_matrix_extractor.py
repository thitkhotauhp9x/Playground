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


def test_optional_r_is_removed_consistently_with_mapper_normalization() -> None:
    result = extract_observations(
        "acre",
        "/ˈeɪkə(r)/",
        (("a", "eɪ"), ("c", "k"), ("r", ""), ("e", "ə")),
        "a|e",
    )

    assert [item.grapheme for item in result.observations] == ["a", "e"]
    assert [item.phoneme for item in result.observations] == ["eɪ", "ə"]
    assert [item.stress for item in result.observations] == ["primary", "unstressed"]
    assert not result.issues


def test_optional_r_coverage_for_adhere() -> None:
    result = extract_observations(
        "adhere",
        "/ədˈhɪə(r)/",
        (("a", "ə"), ("d", "d"), ("h", "h"), ("e", ""), ("r", ""), ("e", "ɪə")),
        "a|e",
    )

    assert [item.grapheme for item in result.observations] == ["a", "e"]
    assert [item.phoneme for item in result.observations] == ["ə", "ɪə"]
    assert len(result.issues) == 1
    assert result.issues[0].reason == "Matched grapheme is silent"
    assert all(issue.reason != "Alignment does not cover normalized IPA" for issue in result.issues)


def test_does_not_treat_u_in_qu_as_a_vowel_digraph_in_acquisition() -> None:
    result = extract_observations(
        "acquisition",
        "/ˌækwɪˈzɪʃn/",
        (("a", "æ"), ("c", ""), ("qu", "kw"), ("i", "ɪ"),
         ("s", "z"), ("i", "ɪ"), ("t", "ʃ"), ("i", ""), ("o", ""), ("n", "n")),
        "ui",
    )

    assert result.observations == ()
    assert not result.issues


def test_does_not_treat_u_in_qu_as_a_vowel_digraph_in_adequate() -> None:
    result = extract_observations(
        "adequate",
        "/ˈædɪkwət/",
        (("a", "æ"), ("d", "d"), ("e", "ɪ"), ("qu", "kw"),
         ("a", "ə"), ("t", "t"), ("e", "")),
        "ua",
    )

    assert result.observations == ()
    assert not result.issues



def test_silent_match_issue_includes_pronunciation_variant_context() -> None:
    result = extract_observations(
        "abuse",
        "/əˈbjuːs/",
        (("a", "ə"), ("b", "b"), ("u", "juː"), ("s", "s"), ("e", "")),
        "e",
        variant_index=2,
    )

    assert result.observations == ()
    assert len(result.issues) == 1
    issue = result.issues[0]
    assert issue.reason == "Matched grapheme is silent"
    assert issue.variant_index == 2
    assert issue.ipa == "/əˈbjuːs/"
    assert issue.grapheme == "e"
    assert issue.alignment_segments == (
        ("a", "ə"), ("b", "b"), ("u", "juː"), ("s", "s"), ("e", ""),
    )
    assert issue.matched_segments == (("e", ""),)
