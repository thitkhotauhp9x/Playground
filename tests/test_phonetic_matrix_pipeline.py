from app.libs.phonetic_mapping.matrix import build_matrix_statistics
from app.libs.phonetic_mapping.processor import MappingResult


def test_pipeline_aggregates_variants_and_preserves_diagnostics() -> None:
    book_alignment = (("b", "b"), ("oo", "ʊ"), ("k", "k"))
    book_variant_alignment = (("b", "b"), ("oo", "uː"), ("k", "k"))
    blood_alignment = (("b", "b"), ("l", "l"), ("oo", "ʌ"), ("d", "d"))
    name_alignment = (("n", "n"), ("a", "eɪ"), ("m", "m"), ("e", ""))
    look_alignment = (("l", "l"), ("oo", "ʊ"), ("k", "k"))

    results = (
        MappingResult(
            index=0,
            word="book",
            phonetic="bʊk",
            mapping="",
            phonetic_alignment=book_alignment,
            phonetic_variants=("bʊk", "buːk"),
            phonetic_variant_alignments=(book_alignment, book_variant_alignment),
        ),
        MappingResult(
            index=1,
            word="blood",
            phonetic="blʌd",
            mapping="",
            phonetic_alignment=blood_alignment,
            phonetic_variants=("blʌd",),
            phonetic_variant_alignments=(blood_alignment,),
        ),
        MappingResult(
            index=2,
            word="name",
            phonetic="neɪm",
            mapping="",
            phonetic_alignment=name_alignment,
            phonetic_variants=("neɪm",),
            phonetic_variant_alignments=(name_alignment,),
        ),
        MappingResult(
            index=3,
            word="unknown",
            phonetic="Not found",
            mapping="Mapping unavailable",
        ),
        MappingResult(
            index=4,
            word="look",
            phonetic="lʊk",
            mapping="",
            phonetic_alignment=look_alignment,
            phonetic_variants=("lʊk", "lʊk"),
            phonetic_variant_alignments=(look_alignment, ()),
        ),
    )

    result = build_matrix_statistics(results)
    statistics = result.statistics
    oo = next(cell for cell in statistics.cells if cell.cell_id == "oo")
    split_a = next(cell for cell in statistics.cells if cell.cell_id == "a...e")

    assert statistics.total_occurrences == 5
    assert statistics.total_unique_words == 4
    assert statistics.total_pronunciation_variants == 5
    assert oo.occurrence_count == 4
    assert oo.tier_p_occurrence_count == 3
    assert oo.tier_u_occurrence_count == 1
    assert split_a.occurrence_count == 1
    assert result.words_without_ipa == ("unknown",)
    assert result.variants_without_alignment == (("look", 1, "lʊk"),)
    assert any(issue.reason == "Matched grapheme is silent" for issue in result.extraction_issues)
    assert result.unclassified_observations == ()
