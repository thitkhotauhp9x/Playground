"""Public API and CLI for the phonetic mapping package."""

import argparse
import os
import sys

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


def _markdown_cell(value: str) -> str:
    """Escape values before placing them in a GitHub Markdown table."""
    return value.replace("|", r"\|").replace("\r", " ").replace("\n", " ").strip()


def main(regex: str | None = None) -> None:
    """Search English words using a caller-supplied regex and report IPA mappings."""
    if regex is None:
        parser = argparse.ArgumentParser(
            description="Find English words by regex and show their phonetic mappings."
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
                mapping_result = map_phonetic(word.lower(), phonetic)
                mapping = format_mapping(mapping_result)
            else:
                mapping = "Mapping unavailable: British phonetic not found"
                phonetic = "Not found"
        except Exception as error:
            errors += 1
            print(f"Unable to process {word!r}: {error}", file=sys.stderr)
            phonetic = "Lookup error"
            mapping = f"Error: {error}"

        rows.append(
            (
                str(index),
                _markdown_cell(word),
                _markdown_cell(phonetic or "Not found"),
                _markdown_cell(mapping),
            )
        )

    lines = [
        "## Phonetic mapping results",
        "",
        f"**Regex:** <code>{_markdown_cell(regex)}</code>",
        "",
        "| # | English word | Phonetic (BrE) | Phonetic mapping |",
        "|---:|---|---|---|",
    ]
    if rows:
        lines.extend("| " + " | ".join(row) + " |" for row in rows)
    else:
        lines.append("| — | No matching words | — | — |")

    report = "\n".join(lines) + "\n"
    print(report)

    summary_path = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary_path:
        with open(summary_path, "a", encoding="utf-8") as summary:
            summary.write(report)

    if errors:
        raise SystemExit(f"{errors} word(s) could not be processed; see the report/log.")


if __name__ == "__main__":
    main()
