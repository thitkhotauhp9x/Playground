from app.libs.phonetic_mapping.matrix import (
    ClassificationResult,
    MATRIX_DEFINITION,
    MatrixObservation,
    UnclassifiedObservation,
    aggregate_matrix,
    classify_observations,
)


def observation(
    word: str,
    phoneme: str,
    occurrence: int,
    *,
    grapheme: str = "oo",
    variant: int = 0,
) -> MatrixObservation:
    return MatrixObservation(
        word=word,
        ipa=f"/{phoneme}/",
        grapheme=grapheme,
        phoneme=phoneme,
        grapheme_start=0,
        grapheme_end=len(grapheme),
        ipa_start=0,
        ipa_end=len(phoneme),
        occurrence_index=occurrence,
        variant_index=variant,
    )


def test_aggregator_separates_occurrences_words_and_variants() -> None:
    observations = (
        observation("bookbook", "ʊ", 0),
        observation("bookbook", "ʊ", 1, variant=0),
        observation("blood", "ʌ", 0, variant=1),
        observation("good", "ʊ", 0),
        observation("train", "eɪ", 0, grapheme="ai"),
    )
    classified = classify_observations(observations, MATRIX_DEFINITION)
    missing = UnclassifiedObservation(
        observation("unknown", "eɪ", 0), "No exact source rule"
    )
    result = aggregate_matrix(
        ClassificationResult(
            classified=classified.classified,
            unclassified=classified.unclassified + (missing,),
        ),
        MATRIX_DEFINITION,
    )

    oo = next(cell for cell in result.cells if cell.cell_id == "oo")
    ai = next(cell for cell in result.cells if cell.cell_id == "ai")
    assert result.total_occurrences == 5
    assert result.total_unique_words == 4
    assert result.total_pronunciation_variants == 4
    assert result.unclassified_observation_count == 2
    assert oo.occurrence_count == 4
    assert oo.unique_word_count == 3
    assert oo.tier_p_occurrence_count == 3
    assert oo.tier_u_occurrence_count == 1
    assert oo.occurrence_percentage == 80.0
    assert oo.unique_word_percentage == 75.0
    assert {(item.phoneme, item.tier, item.occurrence_count) for item in oo.phonemes} == {
        ("ʊ", "P", 3),
        ("ʌ", "U", 1),
    }
    assert oo.examples == ("blood", "bookbook", "good")
    assert ai.occurrence_count == 1


def test_aggregator_includes_zero_count_cells() -> None:
    result = aggregate_matrix(ClassificationResult((), ()), MATRIX_DEFINITION)
    assert len(result.cells) == 51
    assert all(cell.occurrence_count == 0 for cell in result.cells)
    assert all(cell.occurrence_percentage == 0.0 for cell in result.cells)


def test_aggregator_rejects_negative_example_limit() -> None:
    import pytest

    with pytest.raises(ValueError, match="example_limit"):
        aggregate_matrix(
            ClassificationResult((), ()), MATRIX_DEFINITION, example_limit=-1
        )
