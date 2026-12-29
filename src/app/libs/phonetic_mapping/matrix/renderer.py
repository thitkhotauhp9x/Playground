"""Render source-backed phonetic matrix statistics as accessible HTML."""
from __future__ import annotations

from html import escape

from .models import MatrixDefinition, MatrixStatistics


def render_matrix_html(
    statistics: MatrixStatistics,
    matrix: MatrixDefinition,
    *,
    title: str = "Phonetic spelling-to-sound matrix",
) -> str:
    """Render six rows, nine columns, source tiers, and observed IPA counts."""
    cells = {(cell.row, cell.column): cell for cell in statistics.cells}
    if len(cells) != len(statistics.cells):
        raise ValueError("Statistics contain duplicate matrix coordinates")
    if len(cells) != 51:
        raise ValueError("Statistics must contain all 51 defined matrix cells")

    for row_index, row in enumerate(matrix.cells):
        for column_index, definition in enumerate(row):
            statistic = cells.get((row_index, column_index))
            if definition is None and statistic is not None:
                raise ValueError("Statistics include an undefined matrix position")
            if definition is not None and statistic is None:
                raise ValueError("Statistics are missing a defined matrix cell")
            if definition is not None and (
                statistic.cell_id != definition.id
                or statistic.grapheme != definition.grapheme
                or statistic.label != definition.label
            ):
                raise ValueError("Statistics do not match the matrix cell definition")

    rows = []
    for row_index in range(6):
        columns = [
            f'<th scope="row">{escape(("a", "e", "i", "o", "u", "-")[row_index])}</th>'
        ]
        for column_index in range(9):
            definition = matrix.cells[row_index][column_index]
            if definition is None:
                columns.append(
                    '<td class="invalid" aria-label="Unused matrix position">—</td>'
                )
                continue

            cell = cells[(row_index, column_index)]
            phoneme_lines = "".join(
                f'<li class="tier-{item.tier.lower()}">'
                f'/{escape(item.phoneme)}/ [{item.tier}] — '
                f'{item.occurrence_count:,} occurrences, '
                f'{item.unique_word_count:,} words</li>'
                for item in cell.phonemes
            ) or '<li class="empty">No corpus observations yet</li>'
            examples = escape(", ".join(cell.examples))
            columns.append(
                f'<td><strong>{escape(cell.label)}</strong>'
                f'<span>{cell.occurrence_count:,} occurrences</span>'
                f'<span>{cell.unique_word_count:,} words</span>'
                f'<span>[P] {cell.tier_p_occurrence_count:,} · '
                f'[U] {cell.tier_u_occurrence_count:,}</span>'
                f'<ul>{phoneme_lines}</ul><small>{examples}</small></td>'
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
        "td ul{padding-left:1rem;margin:.5rem 0}td li{margin:.2rem 0}"
        ".tier-p{color:#1f4e5f}.tier-u{color:#8a5600}"
        ".invalid{background:#eee;color:#777;text-align:center}"
        ".empty{color:#777}.summary{margin:.5rem 0 1rem}</style></head><body>"
        f"<h1>{escape(title)}</h1>"
        f'<p class="summary">Occurrences: {statistics.total_occurrences:,} · '
        f"Unique words: {statistics.total_unique_words:,} · "
        f"Pronunciation variants: {statistics.total_pronunciation_variants:,} · "
        f"Unclassified: {statistics.unclassified_observation_count:,}</p>"
        "<table><thead><tr><th scope=\"col\">Row</th>"
        + "".join(
            f'<th scope="col">{escape(label)}</th>'
            for label in ("a", "e", "i", "o", "u", "…e", "y", "r", "w")
        )
        + "</tr></thead><tbody>" + "".join(rows) + "</tbody></table>"
        "</body></html>"
    )
