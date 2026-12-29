import re

from app.libs.phonetic_mapping.matrix import (
    CellStatistics,
    MatrixCell,
    MatrixDefinition,
    MatrixStatistics,
    render_matrix_html,
)


def make_matrix() -> MatrixDefinition:
    cells = [
        MatrixCell("<script>" if index == 0 else f"g{index}", f"p{index}", "P" if index < 45 else "U")
        for index in range(51)
    ] + [None, None, None]
    return MatrixDefinition(tuple(
        tuple(cells[start:start + 9]) for start in range(0, 54, 9)
    ))


def make_statistics() -> MatrixStatistics:
    cells = tuple(
        CellStatistics(
            row=index // 9,
            column=index % 9,
            grapheme="<script>" if index == 0 else f"g{index}",
            phoneme=f"p{index}",
            tier="P" if index < 45 else "U",
            occurrence_count=1,
            unique_word_count=1,
            pronunciation_variant_count=1,
            occurrence_percentage=100 / 51,
            unique_word_percentage=100 / 51,
            examples=("example",),
        )
        for index in range(51)
    )
    return MatrixStatistics(
        cells=cells,
        total_occurrences=51,
        total_unique_words=51,
        total_pronunciation_variants=51,
        unclassified_observation_count=2,
    )


def test_renderer_outputs_six_rows_and_nine_columns() -> None:
    html = render_matrix_html(make_statistics(), make_matrix())
    assert html.count("<tr>") == 7  # header row plus six matrix rows
    assert len(re.findall(r'<th scope="col">', html)) == 10  # row header + nine columns
    assert html.count("<td") == 54


def test_renderer_escapes_untrusted_grapheme_and_title() -> None:
    html = render_matrix_html(
        make_statistics(), make_matrix(), title="<img src=x onerror=alert(1)>"
    )
    assert "<script>" not in html
    assert "<img src=x" not in html
    assert "&lt;script&gt;" in html
    assert "&lt;img" in html


def test_renderer_displays_unclassified_count() -> None:
    html = render_matrix_html(make_statistics(), make_matrix())
    assert "Unclassified: 2" in html


def test_renderer_rejects_duplicate_coordinates() -> None:
    statistics = make_statistics()
    duplicate = MatrixStatistics(
        cells=statistics.cells + (statistics.cells[0],),
        total_occurrences=statistics.total_occurrences,
        total_unique_words=statistics.total_unique_words,
        total_pronunciation_variants=statistics.total_pronunciation_variants,
        unclassified_observation_count=statistics.unclassified_observation_count,
    )
    import pytest

    with pytest.raises(ValueError, match="duplicate"):
        render_matrix_html(duplicate, make_matrix())
