"""Public API and CLI for the phonetic mapping package."""

import argparse
import csv
import os
import sys
import time
from pathlib import Path

from app.libs.dictionaries.oxford_cache import finalize_oxford_cache

from .inventory import PHONEME_MAPPING
from .mapper import map_phonetic
from .phonemes import get_phonemes, normalize_ipa, tokenize_ipa
from .rendering import render_mapping_result
from .reporting import render_pronunciation_report
from .tokenizer import tokenize_spelling
from .workers import process_words

__all__ = [
    "PHONEME_MAPPING", "get_phonemes", "main", "map_phonetic",
    "normalize_ipa", "render_mapping_result", "tokenize_ipa", "tokenize_spelling",
]

CSV_HEADERS = ("No.", "English word", "Phonetic (BrE)", "Phonetic mapping")


def main(regex: str | None = None, max_workers: int | None = None) -> None:
    """Search English words by regex and export phonetic mapping reports."""
    if regex is None:
        parser = argparse.ArgumentParser(
            description="Find English words by regex and export their phonetic mappings."
        )
        parser.add_argument("regex", help="Regular expression passed to RegexDict.")
        parser.add_argument(
            "--max-workers", type=int, default=None,
            help="Maximum concurrent Oxford lookups (default and hard cap: 4)."
        )
        args = parser.parse_args()
        regex, max_workers = args.regex, args.max_workers

    if max_workers is None and os.environ.get("MAX_WORKERS"):
        try:
            max_workers = int(os.environ["MAX_WORKERS"])
        except ValueError as error:
            raise SystemExit("MAX_WORKERS must be an integer.") from error

    from app.libs.dictionaries.regex_dict import RegexDict

    words = list(RegexDict(regex=regex).find())
    started_at = time.perf_counter()
    results, effective_workers = process_words(words, max_workers=max_workers)
    elapsed_seconds = time.perf_counter() - started_at
    cache_metrics = finalize_oxford_cache()

    rows: list[tuple[str, str, str, str]] = []
    errors = 0
    for result in results:
        if result.error:
            errors += 1
            print(f"Unable to process {result.word!r}: {result.error}", file=sys.stderr)
        rows.append((
            str(result.index), result.word, result.phonetic or "Not found", result.mapping
        ))

    output_path = Path(
        os.environ.get("PHONETIC_MAPPING_CSV", "phonetic-mapping-results.csv")
    )
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", encoding="utf-8-sig", newline="") as csv_file:
        writer = csv.writer(csv_file)
        writer.writerow(CSV_HEADERS)
        writer.writerows(rows)

    report_path = Path(
        os.environ.get("PHONETIC_MAPPING_REPORT", "phonetic-mapping-report.md")
    )
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(render_pronunciation_report(regex, results), encoding="utf-8")

    with output_path.open("r", encoding="utf-8-sig", newline="") as csv_file:
        sys.stdout.write(csv_file.read())

    summary_path = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary_path:
        summary = (
            "## Phonetic mapping lookup\n\n"
            f"- **Regex:** {regex}\n"
            f"- **Words found:** {len(rows)}\n"
            f"- **Workers requested:** {max_workers if max_workers is not None else 'default'}\n"
            f"- **Workers effective:** {effective_workers}\n"
            f"- **Successful:** {len(rows) - errors}\n"
            f"- **Failed:** {errors}\n"
            f"- **Cache hits:** {cache_metrics['cache_hits']}\n"
            f"- **Cache misses:** {cache_metrics['cache_misses']}\n"
            f"- **Cache writes:** {cache_metrics['cache_writes']}\n"
            f"- **Cache errors:** {cache_metrics['cache_errors']}\n"
            f"- **Elapsed:** {elapsed_seconds:.2f}s\n"
            f"- **CSV file:** {output_path.name} (available in workflow artifacts)\n"
            f"- **Pronunciation report:** {report_path.name} (available in workflow artifacts)\n"
        )
        with open(summary_path, "a", encoding="utf-8") as summary_file:
            summary_file.write(summary)

    if errors:
        raise SystemExit(
            f"{errors} word(s) could not be processed; see the CSV and Markdown artifacts."
        )


if __name__ == "__main__":
    main()
