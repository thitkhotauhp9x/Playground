import csv

import app.libs.phonetic_mapping.main as phonetic_mapping
from app.libs.phonetic_mapping.processor import MappingResult
from app.libs.phonetic_mapping.reporting import format_mapping


def test_format_mapping_renders_grapheme_phoneme_pairs() -> None:
    assert format_mapping([("c", "k"), ("a", "æ"), ("t", "t")]) == (
        "c → k; a → æ; t → t"
    )


def test_format_mapping_marks_silent_graphemes() -> None:
    assert format_mapping([("k", "k"), ("e", "")]) == "k → k; e → ∅ (silent)"


def test_format_mapping_handles_missing_alignment() -> None:
    assert format_mapping(None) == "No valid phonetic mapping"


def test_format_mapping_handles_empty_alignment() -> None:
    assert format_mapping([]) == "Empty mapping"


def test_main_uses_input_regex_and_writes_ordered_csv(
    monkeypatch,
    tmp_path,
    capsys,
) -> None:
    received: dict[str, str | int | None] = {}

    class FakeRegexDict:
        def __init__(self, regex: str) -> None:
            received["regex"] = regex

        def find(self):
            return iter(["cat", "dog"])

    def fake_process_words(words: list[str], max_workers: int | None):
        received["words"] = len(words)
        received["max_workers"] = max_workers
        # Deliberately return complete results in input order, as workers.py guarantees.
        return [
            MappingResult(1, "cat", "kæt", "c → k; a → æ; t → t"),
            MappingResult(2, "dog", "dɒɡ", "d → d; o → ɒ; g → ɡ"),
        ], 3

    monkeypatch.setattr(
        "app.libs.dictionaries.regex_dict.RegexDict",
        FakeRegexDict,
    )
    monkeypatch.setattr(phonetic_mapping, "process_words", fake_process_words)

    csv_path = tmp_path / "results.csv"
    summary = tmp_path / "summary.md"
    monkeypatch.setenv("PHONETIC_MAPPING_CSV", str(csv_path))
    monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(summary))

    phonetic_mapping.main("cat$", max_workers=3)

    output = capsys.readouterr().out
    with csv_path.open(encoding="utf-8-sig", newline="") as csv_file:
        rows = list(csv.reader(csv_file))

    assert received == {"regex": "cat$", "words": 2, "max_workers": 3}
    assert rows == [
        ["No.", "English word", "Phonetic (BrE)", "Phonetic mapping"],
        ["1", "cat", "kæt", "c → k; a → æ; t → t"],
        ["2", "dog", "dɒɡ", "d → d; o → ɒ; g → ɡ"],
    ]
    assert output.replace(chr(13) + chr(10), chr(10)) == csv_path.read_text(encoding="utf-8-sig")
    summary_text = summary.read_text(encoding="utf-8")
    assert "Workers effective:** 3" in summary_text
    assert "Successful:** 2" in summary_text
    assert "CSV file:" in summary_text
    assert "|" not in summary_text


def test_main_writes_partial_results_before_reporting_failures(
    monkeypatch,
    tmp_path,
) -> None:
    class FakeRegexDict:
        def __init__(self, regex: str) -> None:
            pass

        def find(self):
            return iter(["good", "bad"])

    def fake_process_words(words: list[str], max_workers: int | None):
        return [
            MappingResult(1, "good", "ɡʊd", "g → ɡ; oo → ʊ; d → d"),
            MappingResult(2, "bad", "Lookup error", "Error: timeout", "TimeoutError: timeout"),
        ], 2

    monkeypatch.setattr("app.libs.dictionaries.regex_dict.RegexDict", FakeRegexDict)
    monkeypatch.setattr(phonetic_mapping, "process_words", fake_process_words)
    csv_path = tmp_path / "partial.csv"
    monkeypatch.setenv("PHONETIC_MAPPING_CSV", str(csv_path))
    monkeypatch.delenv("GITHUB_STEP_SUMMARY", raising=False)

    import pytest

    with pytest.raises(SystemExit, match="1 word"):
        phonetic_mapping.main(".*", max_workers=2)

    with csv_path.open(encoding="utf-8-sig", newline="") as csv_file:
        rows = list(csv.reader(csv_file))
    assert len(rows) == 3
    assert rows[1][1] == "good"
    assert rows[2][1] == "bad"
