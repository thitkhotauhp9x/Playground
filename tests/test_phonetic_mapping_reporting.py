import csv

import app.libs.phonetic_mapping.main as phonetic_mapping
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


def test_main_uses_input_regex_and_writes_csv(
    monkeypatch,
    tmp_path,
    capsys,
) -> None:
    received: dict[str, str] = {}

    class FakeRegexDict:
        def __init__(self, regex: str) -> None:
            received["regex"] = regex

        def find(self):
            return iter(["cat"])

    class FakeOxfordDictionary:
        def __init__(self, word: str, timeout: int) -> None:
            received["word"] = word
            received["timeout"] = str(timeout)

        def phonetic_br(self) -> str:
            return "kæt"

    monkeypatch.setattr(phonetic_mapping, "RegexDict", FakeRegexDict)
    monkeypatch.setattr(
        phonetic_mapping, "OxfordLearnerDictionary", FakeOxfordDictionary
    )
    monkeypatch.setattr(
        phonetic_mapping,
        "map_phonetic",
        lambda word, phonetic: [("c", "k"), ("a", "æ"), ("t", "t")],
    )
    csv_path = tmp_path / "results.csv"
    summary = tmp_path / "summary.md"
    monkeypatch.setenv("PHONETIC_MAPPING_CSV", str(csv_path))
    monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(summary))

    phonetic_mapping.main("cat$")

    output = capsys.readouterr().out
    with csv_path.open(encoding="utf-8-sig", newline="") as csv_file:
        rows = list(csv.reader(csv_file))

    assert received == {"regex": "cat$", "word": "cat", "timeout": "20"}
    assert rows == [
        ["No.", "English word", "Phonetic (BrE)", "Phonetic mapping"],
        ["1", "cat", "kæt", "c → k; a → æ; t → t"],
    ]
    assert output.replace("\r\n", "\n") == csv_path.read_text(encoding="utf-8-sig")
    summary_text = summary.read_text(encoding="utf-8")
    assert "Words found:** 1" in summary_text
    assert "CSV file:" in summary_text
    assert "|" not in summary_text
