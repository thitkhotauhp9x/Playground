import app.libs.phonetic_mapping.processor as processor


def test_process_word_maps_successfully(monkeypatch) -> None:
    class FakeOxfordDictionary:
        def __init__(self, word: str, timeout: int) -> None:
            assert word == "cat"
            assert timeout == 20

        def phonetics_br(self) -> tuple[str, ...]:
            return ("kæt", "kæt")

    monkeypatch.setattr(processor, "OxfordLearnerDictionary", FakeOxfordDictionary)
    monkeypatch.setattr(
        processor,
        "map_phonetic",
        lambda word, phonetic: [("c", "k"), ("a", "æ"), ("t", "t")],
    )

    result = processor.process_word((3, "cat"))

    assert result.index == 3
    assert result.word == "cat"
    assert result.phonetic == "kæt"
    assert result.mapping == "c → k; a → æ; t → t"
    assert result.phonetic_alignment == (("c", "k"), ("a", "æ"), ("t", "t"))
    assert result.phonetic_variants == ("kæt",)
    assert result.phonetic_variant_alignments == ((("c", "k"), ("a", "æ"), ("t", "t")),)
    assert result.error is None


def test_process_word_isolates_lookup_failure(monkeypatch) -> None:
    class FailingOxfordDictionary:
        def __init__(self, word: str, timeout: int) -> None:
            raise TimeoutError("Oxford lookup timed out")

    monkeypatch.setattr(processor, "OxfordLearnerDictionary", FailingOxfordDictionary)
    result = processor.process_word((2, "failed"))

    assert result.index == 2
    assert result.word == "failed"
    assert result.phonetic == "Lookup error"
    assert result.mapping == "Error: Oxford lookup timed out"
    assert result.error == "TimeoutError: Oxford lookup timed out"


def test_process_word_handles_missing_pronunciation(monkeypatch) -> None:
    class MissingOxfordDictionary:
        def __init__(self, word: str, timeout: int) -> None:
            pass

        def phonetics_br(self) -> tuple[str, ...]:
            return ()

    monkeypatch.setattr(processor, "OxfordLearnerDictionary", MissingOxfordDictionary)
    result = processor.process_word((1, "unknown"))

    assert result.phonetic == "Not found"
    assert result.mapping == "Mapping unavailable: British phonetic not found"
    assert result.error is None



def test_process_word_aligns_each_distinct_pronunciation_variant(monkeypatch) -> None:
    class FakeOxfordDictionary:
        def __init__(self, word: str, timeout: int) -> None:
            pass

        def phonetics_br(self) -> tuple[str, ...]:
            return ("bʊk", "buːk", "bʊk")

    def fake_map(word: str, phonetic: str):
        if phonetic == "bʊk":
            return [("b", "b"), ("oo", "ʊ"), ("k", "k")]
        return [("b", "b"), ("oo", "uː"), ("k", "k")]

    monkeypatch.setattr(processor, "OxfordLearnerDictionary", FakeOxfordDictionary)
    monkeypatch.setattr(processor, "map_phonetic", fake_map)

    result = processor.process_word((5, "book"))

    assert result.phonetic_variants == ("bʊk", "buːk")
    assert result.phonetic_alignment == (("b", "b"), ("oo", "ʊ"), ("k", "k"))
    assert result.phonetic_variant_alignments == (
        (("b", "b"), ("oo", "ʊ"), ("k", "k")),
        (("b", "b"), ("oo", "uː"), ("k", "k")),
    )
