"""Render aggregated phonetic statistics as a self-contained HTML matrix."""
from __future__ import annotations

from html import escape

from .models import MatrixDefinition, MatrixStatistics


def render_matrix_html(
    statistics: MatrixStatistics,
    matrix: MatrixDefinition,
    *,
    title: str = "Phonetic spelling-to-sound matrix",
) -> str:
    """Render the six-by-nine matrix, including its three unused positions."""
    cells = {(cell.row, cell.column): cell for cell in statistics.cells}
    if len(cells) != len(statistics.cells):
        raise ValueError("Statistics contain duplicate matrix coordinates")
    if len(cells) != 51:
        raise ValueError("Statistics must contain all 51 defined matrix cells")
    if any(not (0 <= row < 6 and 0 <= column < 9) for row, column in cells):
        raise ValueError("Statistics contain out-of-range matrix coordinates")
    for row_index, row in enumerate(matrix.cells):
        for column_index, definition in enumerate(row):
            statistic = cells.get((row_index, column_index))
            if definition is None and statistic is not None:
                raise ValueError("Statistics include an undefined matrix position")
            if definition is not None and statistic is None:
                raise ValueError("Statistics are missing a defined matrix cell")
            if definition is not None and (
                statistic.grapheme.casefold() != definition.grapheme.casefold()
                or statistic.phoneme != definition.phoneme
                or statistic.tier != definition.tier
            ):
                raise ValueError("Statistics do not match the matrix cell definition")

    rows = []
    for row_index in range(6):
        columns = [f'<th scope="row">{row_index + 1}</th>']
        for column_index in range(9):
            definition = matrix.cells[row_index][column_index]
            if definition is None:
                columns.append('<td class="invalid" aria-label="Unused matrix position">—</td>')
                continue
            cell = cells[(row_index, column_index)]

            grapheme = escape(cell.grapheme)
            phoneme = escape(cell.phoneme)
            tier = escape(cell.tier)
            examples = escape(", ".join(cell.examples))
            columns.append(
                f'<td class="tier-{tier.lower()}">'
                f'<strong>{grapheme} → /{phoneme}/</strong>'
                f'<span class="tier">[{tier}]</span>'
                f'<span>{cell.occurrence_count:,} occurrences</span>'
                f'<span>{cell.unique_word_count:,} words</span>'
                f'<span>{cell.occurrence_percentage:.2f}% of occurrences</span>'
                f'<span>{cell.unique_word_percentage:.2f}% of words</span>'
                f'<small>{examples}</small></td>'
            )
        rows.append("<tr>" + "".join(columns) + "</tr>")

    return (
        "<!doctype html><html lang=\"en\"><head><meta charset=\"utf-8\">"
        f"<title>{escape(title)}</title>"
        "<meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">"
        "<style>body{font:14px system-ui,sans-serif;margin:2rem;color:#222}"
        "table{border-collapse:collapse;width:100%;table-layout:fixed}"
        "th,td{border:1px solid #bbb;padding:.5rem;vertical-align:top}"
        "td{min-width:7rem}td span,td small{display:block;margin-top:.25rem}"
        ".tier-p{background:#eef7ee}.tier-u{background:#fff5e6}"
        ".invalid{background:#eee;color:#777;text-align:center}"
        ".summary{margin:.5rem 0 1rem}</style></head><body>"
        f"<h1>{escape(title)}</h1>"
        f'<p class="summary">Occurrences: {statistics.total_occurrences:,} · '
        f"Unique words: {statistics.total_unique_words:,} · "
        f"Pronunciation variants: {statistics.total_pronunciation_variants:,} · "
        f"Unclassified: {statistics.unclassified_observation_count:,}</p>"
        "<table><thead><tr><th scope=\"col\">Row</th>"
        + "".join(f'<th scope="col">{index}</th>' for index in range(1, 10))
        + "</tr></thead><tbody>" + "".join(rows) + "</tbody></table>"
        "</body></html>"
    )
