from dataclasses import replace

import pytest

from app.libs.phonetic_mapping.matrix import (
    MatrixCell,
    MatrixDefinition,
    MatrixObservation,
    classify_observations,
)



def make_matrix() -> MatrixDefinition:
    defined = [
        MatrixCell(f"g{index}", f"p{index}", "P" if index < 45 else "U")
        for index in range(51)
    ]
    cells = defined + [None, None, None]
    rows = tuple(tuple(cells[start:start + 9]) for start in range(0, 54, 9))
    return MatrixDefinition(rows)



def make_observation(grapheme: str, phoneme: str) -> MatrixObservation:
    return MatrixObservation(
        word="example", ipa="ɪɡˈzɑːmpəl", grapheme=grapheme, phoneme=phoneme,
        grapheme_start=0, grapheme_end=len(grapheme),
        ipa_start=0, ipa_end=len(phoneme), occurrence_index=0,
    )



def test_matrix_requires_six_rows_and_nine_columns() -> None:
    with pytest.raises(ValueError, match="6 rows"):
        MatrixDefinition(tuple(tuple() for _ in range(5)))



def test_matrix_requires_exactly_51_defined_cells() -> None:
    with pytest.raises(ValueError, match="51 defined cells"):
        MatrixDefinition(tuple(tuple([None] * 9) for _ in range(6)))



def test_matrix_rejects_duplicate_grapheme_phoneme_pairs() -> None:
    cells = [MatrixCell(f"g{i}", f"p{i}", "P") for i in range(50)]
    cells.append(MatrixCell("g0", "p0", "U"))
    cells.extend([None, None, None])
    rows = tuple(tuple(cells[i:i + 9]) for i in range(0, 54, 9))
    with pytest.raises(ValueError, match="duplicate"):
        MatrixDefinition(rows)



def test_classifier_assigns_exact_pair_and_preserves_tier() -> None:
    matrix = make_matrix()
    result = classify_observations((make_observation("g47", "p47"),), matrix)
    assert len(result.classified) == 1
    assert result.classified[0].row == 5
    assert result.classified[0].column == 2
    assert result.classified[0].tier == "U"
    assert result.unclassified == ()



def test_classifier_does_not_guess_unconfigured_pairs() -> None:
    result = classify_observations((make_observation("oo", "ʊ"),), make_matrix())
    assert result.classified == ()
    assert len(result.unclassified) == 1
    assert "No exact matrix cell" in result.unclassified[0].reason



def test_classifier_keeps_repeated_observations_separate() -> None:
    observation = make_observation("g2", "p2")
    repeated = replace(observation, occurrence_index=1)
    result = classify_observations((observation, repeated), make_matrix())
    assert len(result.classified) == 2
    assert [item.observation.occurrence_index for item in result.classified] == [0, 1]

def test_source_matrix_preserves_new_and_rare_group_membership() -> None:
    defined = [
        cell
        for row in MATRIX_DEFINITION.cells
        for cell in row
        if cell is not None
    ]
    assert sum("new11" in cell.groups for cell in defined) == 11
    assert sum("rare6" in cell.groups for cell in defined) == 6
    assert sum("supp5" in cell.groups for cell in defined) == 5
    assert sum("single6" in cell.groups for cell in defined) == 6
