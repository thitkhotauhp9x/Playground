import csv

import pytest

import app.libs.phonetic_mapping.main as phonetic_mapping
from app.libs.phonetic_mapping.processor import MappingResult
from app.libs.phonetic_mapping.reporting import (
    build_pronunciation_distribution,
    format_mapping,
    render_pronunciation_report,
)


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


def _result(
    index: int,
    word: str,
    ipa: str,
    alignment: tuple[tuple[str, str], ...],
    variants: tuple[str, ...] = (),
) -> MappingResult:
    return MappingResult(
        index, word, ipa, format_mapping(alignment), None, alignment, variants or (ipa,)
    )


def test_distribution_uses_aligned_ipa_and_sorts_by_frequency() -> None:
    results = [
        _result(1, "coal", "kəʊl", (("c", "k"), ("oa", "əʊ"), ("l", "l"))),
        _result(2, "goal", "ɡəʊl", (("g", "ɡ"), ("oa", "əʊ"), ("l", "l"))),
        _result(3, "foal", "fəʊl", (("f", "f"), ("oa", "əʊ"), ("l", "l"))),
        _result(4, "salt", "sɔːlt", (("s", "s"), ("a", "ɔː"), ("l", "l"), ("t", "t"))),
    ]
    total, with_ipa, groups, unclassified = build_pronunciation_distribution(
        "oa|a", results
    )

    assert total == 4
    assert with_ipa == 4
    assert [(group.spelling, group.ipa, len(group.words)) for group in groups] == [
        ("oa", "əʊ", 3),
        ("a", "ɔː", 1),
    ]
    assert groups[0].example == "coal"
    assert unclassified == ()


def test_distribution_counts_word_once_and_keeps_variants_visible() -> None:
    result = _result(
        1,
        "banana",
        "bəˈnɑːnə",
        (("b", "b"), ("a", "ə"), ("n", "n"), ("a", "ɑː"), ("n", "n"), ("a", "ə")),
        ("bəˈnɑːnə", "bəˈnænə"),
    )
    total, with_ipa, groups, _ = build_pronunciation_distribution("a", [result])
    assert (total, with_ipa) == (1, 1)
    assert sum(len(group.words) for group in groups) == 1
    assert groups[0].variants[0][1] == ("bəˈnɑːnə", "bəˈnænə")


def test_distribution_does_not_assign_partial_multiletter_graphemes() -> None:
    result = _result(1, "coal", "kəʊl", (("c", "k"), ("oa", "əʊ"), ("l", "l")))
    total, with_ipa, groups, unclassified = build_pronunciation_distribution("o", [result])
    assert (total, with_ipa, len(groups)) == (1, 1, 0)
    assert unclassified[0].word == "coal"


def test_distribution_reports_missing_ipa_and_alignment() -> None:
    results = [
        MappingResult(1, "unknown", "Not found", "Mapping unavailable"),
        MappingResult(2, "misaligned", "mɪs", "No alignment"),
    ]
    total, with_ipa, groups, unclassified = build_pronunciation_distribution("a", results)
    assert (total, with_ipa, len(groups)) == (2, 1, 0)
    assert [item.word for item in unclassified] == ["unknown", "misaligned"]
    assert "BrE IPA unavailable" in unclassified[0].reason


def test_report_contains_percentages_examples_and_policy() -> None:
    results = [
        _result(1, "coal", "kəʊl", (("c", "k"), ("oa", "əʊ"), ("l", "l"))),
        _result(2, "goal", "ɡəʊl", (("g", "ɡ"), ("oa", "əʊ"), ("l", "l"))),
    ]
    report = render_pronunciation_report("oa", results)
    assert "| Pronunciation group | BrE IPA | Word count |" in report
    assert "coal (/əʊ/)" in report
    assert "leftmost match" in report
    assert "first listed variant" in report


def test_main_writes_ordered_csv_and_markdown_report(monkeypatch, tmp_path, capsys) -> None:
    received: dict[str, str | int | None] = {}

    class FakeRegexDict:
        def __init__(self, regex: str) -> None:
            received["regex"] = regex

        def find(self):
            return iter(["cat", "dog"])

    def fake_process_words(words: list[str], max_workers: int | None):
        received["words"] = len(words)
        received["max_workers"] = max_workers
        return [
            _result(1, "cat", "kæt", (("c", "k"), ("a", "æ"), ("t", "t"))),
            _result(2, "dog", "dɒɡ", (("d", "d"), ("o", "ɒ"), ("g", "ɡ"))),
        ], 3

    monkeypatch.setattr("app.libs.dictionaries.regex_dict.RegexDict", FakeRegexDict)
    monkeypatch.setattr(phonetic_mapping, "process_words", fake_process_words)
    monkeypatch.setattr(phonetic_mapping, "finalize_oxford_cache", lambda: {
        "cache_hits": 0, "cache_misses": 2, "cache_writes": 2, "cache_errors": 0,
    })
    csv_path = tmp_path / "results.csv"
    report_path = tmp_path / "report.md"
    summary = tmp_path / "summary.md"
    monkeypatch.setenv("PHONETIC_MAPPING_CSV", str(csv_path))
    monkeypatch.setenv("PHONETIC_MAPPING_REPORT", str(report_path))
    monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(summary))

    phonetic_mapping.main("a", max_workers=3)

    output = capsys.readouterr().out
    with csv_path.open(encoding="utf-8-sig", newline="") as csv_file:
        rows = list(csv.reader(csv_file))
    assert received == {"regex": "a", "words": 2, "max_workers": 3}
    assert rows == [
        ["No.", "English word", "Phonetic (BrE)", "Phonetic mapping"],
        ["1", "cat", "kæt", "c → k; a → æ; t → t"],
        ["2", "dog", "dɒɡ", "d → d; o → ɒ; g → ɡ"],
    ]
    assert output.replace(chr(13) + chr(10), chr(10)) == csv_path.read_text(encoding="utf-8-sig")
    assert "coal" not in report_path.read_text(encoding="utf-8")
    summary_text = summary.read_text(encoding="utf-8")
    assert "Workers effective:** 3" in summary_text
    assert "Successful:** 2" in summary_text
    assert "Pronunciation report:" in summary_text
    assert "|" not in summary_text


def test_main_writes_partial_results_before_reporting_failures(monkeypatch, tmp_path) -> None:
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
    monkeypatch.setattr(phonetic_mapping, "finalize_oxford_cache", lambda: {
        "cache_hits": 0, "cache_misses": 2, "cache_writes": 0, "cache_errors": 0,
    })
    monkeypatch.setenv("PHONETIC_MAPPING_CSV", str(tmp_path / "partial.csv"))
    monkeypatch.setenv("PHONETIC_MAPPING_REPORT", str(tmp_path / "partial.md"))
    monkeypatch.delenv("GITHUB_STEP_SUMMARY", raising=False)

    with pytest.raises(SystemExit, match="1 word"):
        phonetic_mapping.main(".*", max_workers=2)

    with (tmp_path / "partial.csv").open(encoding="utf-8-sig", newline="") as csv_file:
        rows = list(csv.reader(csv_file))
    assert len(rows) == 3
    assert rows[1][1] == "good"
    assert rows[2][1] == "bad"
