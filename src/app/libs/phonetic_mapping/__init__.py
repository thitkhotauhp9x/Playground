"""Public API and CLI for the phonetic mapping package."""

import argparse
import csv
import os
import sys
from pathlib import Path

from app.libs.dictionaries.oxford_leaner_dictionary import OxfordLearnerDictionary
from app.libs.dictionaries.regex_dict import RegexDict

from .inventory import PHONEME_MAPPING
from .mapper import map_phonetic
from .phonemes import get_phonemes, normalize_ipa, tokenize_ipa
from .rendering import render_mapping_result
from .reporting import format_mapping
from .tokenizer import tokenize_spelling

__all__ = [
    "PHONEME_MAPPING",
    "get_phonemes",
    "main",
    "map_phonetic",
    "normalize_ipa",
    "render_mapping_result",
    "tokenize_ipa",
    "tokenize_spelling",
]

CSV_HEADERS = (
    "No.",
    "English word",
    "Phonetic (BrE)",
    "Phonetic mapping",
)


def main(regex: str | None = None) -> None:
    """Search English words using a caller-supplied regex and write a CSV report."""
    if regex is None:
        parser = argparse.ArgumentParser(
            description="Find English words by regex and export their phonetic mappings."
        )
        parser.add_argument("regex", help="Regular expression passed to RegexDict.")
        args = parser.parse_args()
        regex = args.regex

    rows: list[tuple[str, str, str, str]] = []
    errors = 0

    for index, word in enumerate(RegexDict(regex=regex).find(), start=1):
        try:
            phonetic = OxfordLearnerDictionary(word, timeout=20).phonetic_br()
            if phonetic:
                mapping = format_mapping(map_phonetic(word.lower(), phonetic))
            else:
                mapping = "Mapping unavailable: British phonetic not found"
                phonetic = "Not found"
        except Exception as error:
            errors += 1
            print(f"Unable to process {word!r}: {error}", file=sys.stderr)
            phonetic = "Lookup error"
            mapping = f"Error: {error}"

        rows.append((str(index), word, phonetic or "Not found", mapping))

    output_path = Path(
        os.environ.get("PHONETIC_MAPPING_CSV", "phonetic-mapping-results.csv")
    )
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", encoding="utf-8-sig", newline="") as csv_file:
        writer = csv.writer(csv_file)
        writer.writerow(CSV_HEADERS)
        writer.writerows(rows)

    with output_path.open("r", encoding="utf-8-sig", newline="") as csv_file:
        report = csv_file.read()
    sys.stdout.write(report)

    summary_path = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary_path:
        summary = (
            "## Phonetic mapping lookup\n\n"
            f"- **Regex:** `{regex}`\n"
            f"- **Words found:** {len(rows)}\n"
            f"- **Lookup errors:** {errors}\n"
            f"- **CSV file:** `{output_path.name}` (available in workflow artifacts)\n"
        )
        with open(summary_path, "a", encoding="utf-8") as summary_file:
            summary_file.write(summary)

    if errors:
        raise SystemExit(f"{errors} word(s) could not be processed; see the CSV artifact and log.")


if __name__ == "__main__":
    main()
