import json

import pytest

from app.libs.phonetic_mapping.matrix.cli import export_artifacts, load_corpus_words


def test_load_corpus_words_deduplicates_case_insensitively_and_respects_limit(tmp_path):
    source = tmp_path / "words.csv"
    source.write_text(
        "word,part_of_speech,level\n"
        "book,n,A1\n"
        "Book,v,B1\n"
        "look,v,A1\n"
        "good,adj,A1\n",
        encoding="utf-8",
    )

    words, metadata = load_corpus_words(source, max_words=2)

    assert words == ["book", "look"]
    assert metadata == {
        "source_rows_read": 3,
        "unique_words_selected": 2,
        "duplicate_rows_skipped": 1,
    }


@pytest.mark.parametrize("limit", [0, 5001])
def test_load_corpus_words_rejects_out_of_range_limit(tmp_path, limit):
    source = tmp_path / "words.csv"
    source.write_text("word\nbook\n", encoding="utf-8")
    with pytest.raises(ValueError, match="max_words"):
        load_corpus_words(source, max_words=limit)


def test_load_corpus_words_requires_word_column(tmp_path):
    source = tmp_path / "words.csv"
    source.write_text("term,level\nbook,A1\n", encoding="utf-8")
    with pytest.raises(ValueError, match="word"):
        load_corpus_words(source, max_words=1)


def test_export_artifacts_writes_html_csv_and_diagnostics(tmp_path):
    paths = export_artifacts(
        [],
        output_dir=tmp_path,
        input_metadata={
            "source_rows_read": 0,
            "unique_words_selected": 0,
            "duplicate_rows_skipped": 0,
        },
        dialect="GB",
        workers=1,
        cache_metrics={"cache_hits": 0, "cache_misses": 0},
    )

    assert all(path.is_file() for path in paths.values())
    html = paths["html"].read_text(encoding="utf-8")
    assert html.count("No corpus observations yet") == 51
    diagnostics = json.loads(paths["diagnostics"].read_text(encoding="utf-8"))
    summary = json.loads(paths["summary"].read_text(encoding="utf-8"))
    assert diagnostics["dialect"] == "GB"
    assert summary["total_occurrences"] == 0
