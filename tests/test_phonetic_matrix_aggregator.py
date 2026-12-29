from app.libs.phonetic_mapping.matrix import (
    ClassifiedObservation,
    ClassificationResult,
    MatrixCell,
    MatrixDefinition,
    MatrixObservation,
    UnclassifiedObservation,
    aggregate_matrix,
)


def make_matrix() -> MatrixDefinition:
    cells = [
        MatrixCell(f"g{i}", f"p{i}", "P" if i < 45 else "U")
        for i in range(51)
    ] + [None, None, None]
    return MatrixDefinition(tuple(
        tuple(cells[start:start + 9]) for start in range(0, 54, 9)
    ))


def observation(
    word: str, ipa: str, occurrence: int, variant: int = 0
) -> MatrixObservation:
    return MatrixObservation(
        word=word, ipa=ipa, grapheme="g0", phoneme="p0",
        grapheme_start=0, grapheme_end=2, ipa_start=0, ipa_end=1,
        occurrence_index=occurrence, variant_index=variant,
    )


def test_aggregator_separates_occurrences_words_and_variants() -> None:
    first = observation("book", "bʊk", 0)
    repeated = observation("book", "bʊk", 1)
    alternate = observation("book", "buːk", 0, variant=1)
    other = MatrixObservation(
        word="look", ipa="lʊk", grapheme="g1", phoneme="p1",
        grapheme_start=0, grapheme_end=2, ipa_start=0, ipa_end=1,
        occurrence_index=0,
    )
    classified = (
        ClassifiedObservation(first, 0, 0, "P"),
        ClassifiedObservation(repeated, 0, 0, "P"),
        ClassifiedObservation(alternate, 0, 0, "P"),
        ClassifiedObservation(other, 0, 1, "P"),
    )
    missing = UnclassifiedObservation(
        observation("blood", "blʌd", 0), "No exact cell"
    )
    result = aggregate_matrix(
        ClassificationResult(classified, (missing,)), make_matrix()
    )

    first_cell = result.cells[0]
    second_cell = result.cells[1]
    assert result.total_occurrences == 4
    assert result.total_unique_words == 2
    assert result.total_pronunciation_variants == 3
    assert result.unclassified_observation_count == 1
    assert first_cell.occurrence_count == 3
    assert first_cell.unique_word_count == 1
    assert first_cell.pronunciation_variant_count == 2
    assert first_cell.occurrence_percentage == 75.0
    assert first_cell.unique_word_percentage == 50.0
    assert first_cell.examples == ("book",)
    assert second_cell.occurrence_count == 1
    assert second_cell.unique_word_count == 1


def test_aggregator_includes_zero_count_cells() -> None:
    result = aggregate_matrix(ClassificationResult((), ()), make_matrix())
    assert len(result.cells) == 51
    assert all(cell.occurrence_count == 0 for cell in result.cells)
    assert all(cell.occurrence_percentage == 0.0 for cell in result.cells)


def test_aggregator_rejects_negative_example_limit() -> None:
    import pytest

    with pytest.raises(ValueError, match="example_limit"):
        aggregate_matrix(ClassificationResult((), ()), make_matrix(), example_limit=-1)