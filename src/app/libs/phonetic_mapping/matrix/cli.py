"""Run bounded Oxford lookups and export phonetic matrix artifacts."""
from __future__ import annotations

import argparse
import csv
from dataclasses import asdict
import json
import os
from pathlib import Path
from typing import Any

from app.libs.dictionaries.oxford_cache import finalize_oxford_cache

from ..processor import MappingResult
from ..workers import process_words, resolve_max_workers
from .pipeline import build_matrix_statistics
from .renderer import render_matrix_html
from .source_data import MATRIX_DEFINITION


DEFAULT_INPUT = Path("output/csv/american_oxford_5000.csv")
DEFAULT_OUTPUT = Path("artifacts/phonetic-matrix")
MAX_CORPUS_WORDS = 5000


def load_corpus_words(
    input_path: str | Path,
    *,
    max_words: int,
) -> tuple[list[str], dict[str, int]]:
    """Load unique spellings in source order, with an explicit batch limit."""
    if not 1 <= max_words <= MAX_CORPUS_WORDS:
        raise ValueError(f"max_words must be between 1 and {MAX_CORPUS_WORDS}")

    words: list[str] = []
    seen: set[str] = set()
    source_rows = 0
    duplicate_rows = 0
    with Path(input_path).open("r", encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        if not reader.fieldnames or "word" not in reader.fieldnames:
            raise ValueError("Input CSV must contain a 'word' column")
        for row in reader:
            source_rows += 1
            word = (row.get("word") or "").strip()
            if not word:
                continue
            key = word.casefold()
            if key in seen:
                duplicate_rows += 1
                continue
            seen.add(key)
            words.append(word)
            if len(words) >= max_words:
                break

    if not words:
        raise ValueError("Input CSV contains no usable words")
    return words, {
        "source_rows_read": source_rows,
        "unique_words_selected": len(words),
        "duplicate_rows_skipped": duplicate_rows,
    }


def _write_json(path: Path, value: Any) -> None:
    path.write_text(
        json.dumps(value, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )


def export_artifacts(
    results: list[MappingResult],
    *,
    output_dir: str | Path,
    input_metadata: dict[str, int],
    dialect: str,
    workers: int,
    cache_metrics: dict[str, int],
) -> dict[str, Path]:
    """Write raw mapping records, statistics, HTML, and diagnostics."""
    destination = Path(output_dir)
    destination.mkdir(parents=True, exist_ok=True)

    pipeline = build_matrix_statistics(results, dialect=dialect)
    statistics = pipeline.statistics

    mapping_records = [asdict(result) for result in results]
    _write_json(destination / "mapping-results.json", mapping_records)
    _write_json(destination / "matrix-statistics.json", asdict(statistics))
    _write_json(destination / "matrix-diagnostics.json", {
        "input": input_metadata,
        "dialect": dialect,
        "workers": workers,
        "mapping_results": len(results),
        "mapping_errors": [
            {"word": result.word, "error": result.error}
            for result in results if result.error
        ],
        "words_without_ipa": pipeline.words_without_ipa,
        "variants_without_alignment": pipeline.variants_without_alignment,
        "extraction_issues": [asdict(issue) for issue in pipeline.extraction_issues],
        "unclassified_observations": [
            {
                "word": item.observation.word,
                "grapheme": item.observation.grapheme,
                "phoneme": item.observation.phoneme,
                "reason": item.reason,
            }
            for item in pipeline.unclassified_observations
        ],
        "cache": cache_metrics,
    })
    (destination / "phonetic-matrix.html").write_text(
        render_matrix_html(statistics, MATRIX_DEFINITION),
        encoding="utf-8",
    )

    with (destination / "matrix-cells.csv").open(
        "w", encoding="utf-8-sig", newline=""
    ) as stream:
        writer = csv.writer(stream)
        writer.writerow((
            "cell_id", "grapheme", "label", "row", "column",
            "tier_p_occurrences", "tier_u_occurrences", "occurrences",
            "unique_words", "pronunciation_variants", "occurrence_percentage",
            "unique_word_percentage", "observed_phonemes", "examples",
        ))
        for cell in statistics.cells:
            writer.writerow((
                cell.cell_id, cell.grapheme, cell.label, cell.row, cell.column,
                cell.tier_p_occurrence_count, cell.tier_u_occurrence_count,
                cell.occurrence_count, cell.unique_word_count,
                cell.pronunciation_variant_count,
                f"{cell.occurrence_percentage:.4f}",
                f"{cell.unique_word_percentage:.4f}",
                "; ".join(
                    f"/{item.phoneme}/ [{item.tier}]: {item.occurrence_count}"
                    for item in cell.phonemes
                ),
                "; ".join(cell.examples),
            ))

    summary = {
        "input": input_metadata,
        "dialect": dialect,
        "workers": workers,
        "mapping_results": len(results),
        "mapping_errors": sum(result.error is not None for result in results),
        "total_occurrences": statistics.total_occurrences,
        "total_unique_words": statistics.total_unique_words,
        "total_pronunciation_variants": statistics.total_pronunciation_variants,
        "unclassified_observations": len(pipeline.unclassified_observations),
        "words_without_ipa": len(pipeline.words_without_ipa),
        "variants_without_alignment": len(pipeline.variants_without_alignment),
        "extraction_issues": len(pipeline.extraction_issues),
        "cache": cache_metrics,
    }
    _write_json(destination / "matrix-summary.json", summary)
    return {
        "html": destination / "phonetic-matrix.html",
        "csv": destination / "matrix-cells.csv",
        "summary": destination / "matrix-summary.json",
        "diagnostics": destination / "matrix-diagnostics.json",
        "mapping": destination / "mapping-results.json",
        "statistics": destination / "matrix-statistics.json",
    }


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Build Oxford-backed phonetic matrix statistics."
    )
    parser.add_argument("--input", type=Path, default=DEFAULT_INPUT)
    parser.add_argument(
        "--max-words", type=int, default=1000,
        help="Maximum unique spellings to process (1-5000; default: 1000).",
    )
    parser.add_argument(
        "--max-workers", type=int, default=4,
        help="Concurrent Oxford requests (1-4; default: 4).",
    )
    parser.add_argument("--dialect", choices=("GB", "US"), default="GB")
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()

    if not 1 <= args.max_workers <= 4:
        parser.error("--max-workers must be between 1 and 4")

    words, input_metadata = load_corpus_words(
        args.input,
        max_words=args.max_words,
    )
    workers = resolve_max_workers(args.max_workers, len(words))
    print(
        f"Selected {len(words)} unique words "
        f"({input_metadata['duplicate_rows_skipped']} duplicate rows skipped); "
        f"effective workers: {workers}."
    )

    results, effective_workers = process_words(words, max_workers=workers)
    cache_metrics = finalize_oxford_cache()
    artifacts = export_artifacts(
        results,
        output_dir=args.output_dir,
        input_metadata=input_metadata,
        dialect=args.dialect,
        workers=effective_workers,
        cache_metrics=cache_metrics,
    )
    for label, path in artifacts.items():
        print(f"{label}: {path}")

    failures = sum(result.error is not None for result in results)
    print(
        f"Completed {len(results)} words; {failures} lookup/alignment errors. "
        f"See matrix-summary.json and matrix-diagnostics.json."
    )
    if failures == len(results):
        raise SystemExit("Every Oxford lookup failed; no usable corpus data was produced.")


if __name__ == "__main__":
    main()
