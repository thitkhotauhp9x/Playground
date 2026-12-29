from dataclasses import replace

import pytest

from app.libs.phonetic_mapping.matrix import (
    MATRIX_DEFINITION,
    MatrixDefinition,
    MatrixObservation,
    classify_observations,
)


def observation(grapheme: str, phoneme: str, *, word: str = "example") -> MatrixObservation:
    return MatrixObservation(
        word=word, ipa=f"/{phoneme}/", grapheme=grapheme, phoneme=phoneme,
        grapheme_start=0, grapheme_end=len(grapheme),
        ipa_start=0, ipa_end=len(phoneme), occurrence_index=0,
    )


def test_source_matrix_has_51_defined_positions() -> None:
    assert len(MATRIX_DEFINITION.cells) == 6
    assert all(len(row) == 9 for row in MATRIX_DEFINITION.cells)
    assert sum(cell is not None for row in MATRIX_DEFINITION.cells for cell in row) == 51


def test_matrix_rejects_invalid_shape_and_duplicate_ids() -> None:
    with pytest.raises(ValueError, match="6 rows"):
        MatrixDefinition(tuple(tuple() for _ in range(5)))
    rows = [list(row) for row in MATRIX_DEFINITION.cells]
    rows[0][1] = replace(rows[0][0], id=rows[0][0].id)
    with pytest.raises(ValueError, match="duplicate cell IDs"):
        MatrixDefinition(tuple(tuple(row) for row in rows))


@pytest.mark.parametrize(
    ("phoneme", "expected_tier"),
    [("uː", "P"), ("ʊ", "P"), ("ʌ", "U"), ("ɔː", "U")],
)
def test_oo_cell_classifies_multiple_source_pronunciations(
    phoneme: str, expected_tier: str
) -> None:
    result = classify_observations(
        (observation("oo", phoneme, word="book"),), MATRIX_DEFINITION
    )
    assert len(result.classified) == 1
    item = result.classified[0]
    assert (item.row, item.column) == (3, 3)
    assert item.tier == expected_tier
    assert not result.unclassified


def test_classifier_respects_gb_us_dialect_labels() -> None:
    gb = classify_observations(
        (observation("ar", "ɑː", word="car"),), MATRIX_DEFINITION, dialect="GB"
    )
    us = classify_observations(
        (observation("ar", "ɑːr", word="car"),), MATRIX_DEFINITION, dialect="US"
    )
    assert gb.classified[0].tier == "P"
    assert us.classified[0].tier == "P"


def test_classifier_handles_split_digraph_context() -> None:
    item = MatrixObservation(
        word="name", ipa="/neɪm/", grapheme="a", phoneme="eɪ",
        grapheme_start=1, grapheme_end=2, ipa_start=1, ipa_end=3,
        occurrence_index=0,
        has_silent_final_e=True,
    )
    result = classify_observations((item,), MATRIX_DEFINITION)
    assert len(result.classified) == 1
    assert (result.classified[0].row, result.classified[0].column) == (0, 5)
    assert result.classified[0].tier == "P"


def test_split_digraph_does_not_fall_back_to_single_letter_rule() -> None:
    item = MatrixObservation(
        word="name", ipa="/nɑːm/", grapheme="a", phoneme="ɑː",
        grapheme_start=1, grapheme_end=2, ipa_start=1, ipa_end=3,
        occurrence_index=0,
        has_silent_final_e=True,
    )
    result = classify_observations((item,), MATRIX_DEFINITION)
    assert result.classified == ()
    assert len(result.unclassified) == 1


def test_classifier_does_not_guess_unconfigured_pairs() -> None:
    result = classify_observations(
        (observation("oo", "eɪ", word="book"),), MATRIX_DEFINITION
    )
    assert result.classified == ()
    assert len(result.unclassified) == 1
    assert "No GB source pronunciation" in result.unclassified[0].reason


def test_classifier_keeps_repeated_observations_separate() -> None:
    first = observation("oo", "ʊ", word="bookbook")
    second = replace(first, occurrence_index=1, grapheme_start=4, grapheme_end=6)
    result = classify_observations((first, second), MATRIX_DEFINITION)
    assert len(result.classified) == 2


def test_source_matrix_preserves_group_metadata() -> None:
    defined = [cell for row in MATRIX_DEFINITION.cells for cell in row if cell]
    assert sum("new11" in cell.groups for cell in defined) == 11
    assert sum("rare6" in cell.groups for cell in defined) == 6
    assert sum("supp5" in cell.groups for cell in defined) == 5
    assert sum("single6" in cell.groups for cell in defined) == 6



def test_pronounced_final_e_does_not_trigger_split_digraph() -> None:
    item = MatrixObservation(
        word="cafe", ipa="/ˈkæfeɪ/", grapheme="a", phoneme="æ",
        grapheme_start=1, grapheme_end=2, ipa_start=1, ipa_end=2,
        occurrence_index=0, has_silent_final_e=False,
    )
    result = classify_observations((item,), MATRIX_DEFINITION)
    assert len(result.classified) == 1
    assert (result.classified[0].row, result.classified[0].column) == (5, 0)
    assert result.classified[0].tier == "P"



def test_unmarked_pronunciation_is_shared_by_gb_and_us() -> None:
    item = observation("ia", "e", word="special")
    gb = classify_observations((item,), MATRIX_DEFINITION, dialect="GB")
    us = classify_observations((item,), MATRIX_DEFINITION, dialect="US")
    assert len(gb.classified) == 1
    assert len(us.classified) == 1
    assert gb.classified[0].tier == "U"
    assert us.classified[0].tier == "U"
