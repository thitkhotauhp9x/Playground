from dataclasses import replace
import re

import pytest

from app.libs.phonetic_mapping.matrix import (
    ClassificationResult,
    MATRIX_DEFINITION,
    MatrixStatistics,
    aggregate_matrix,
    render_matrix_html,
)


def make_statistics() -> MatrixStatistics:
    return aggregate_matrix(ClassificationResult((), ()), MATRIX_DEFINITION)


def test_renderer_outputs_six_rows_nine_columns_and_51_cells() -> None:
    html = render_matrix_html(make_statistics(), MATRIX_DEFINITION)
    assert html.count("<tr>") == 7  # header plus six matrix rows
    assert len(re.findall(r'<th scope="col">', html)) == 9
    assert html.count("<td ") == 54
    assert html.count("No corpus observations yet") == 51


def test_renderer_escapes_untrusted_title_and_examples() -> None:
    statistics = make_statistics()
    first = replace(statistics.cells[0], examples=("<script>alert(1)</script>",))
    updated = replace(statistics, cells=(first,) + statistics.cells[1:])
    html = render_matrix_html(
        updated, MATRIX_DEFINITION, title="<img src=x onerror=alert(1)>"
    )
    assert "<script>" not in html
    assert "<img src=x" not in html
    assert "&lt;script&gt;" in html
    assert "&lt;img" in html


def test_renderer_displays_unclassified_count() -> None:
    html = render_matrix_html(make_statistics(), MATRIX_DEFINITION)
    assert "Unclassified: 0" in html


def test_renderer_rejects_duplicate_coordinates() -> None:
    statistics = make_statistics()
    duplicate = replace(
        statistics,
        cells=statistics.cells + (statistics.cells[0],),
    )
    with pytest.raises(ValueError, match="duplicate"):
        render_matrix_html(duplicate, MATRIX_DEFINITION)
