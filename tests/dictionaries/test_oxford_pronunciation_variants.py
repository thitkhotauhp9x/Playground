import app.libs.dictionaries.oxford_leaner_dictionary as oxford


def test_phonetics_br_returns_all_distinct_variants(monkeypatch) -> None:
    class FakeNode:
        def __init__(self, text: str) -> None:
            self.text = text

        def get_text(self, strip: bool = False) -> str:
            return self.text.strip() if strip else self.text

    class FakeSoup:
        def select(self, selector: str):
            assert selector == "div.top-container div.phons_br span.phon"
            return [FakeNode("kæt"), FakeNode("kɑːt"), FakeNode("kæt")]

    monkeypatch.setattr(
        oxford.OxfordLearnerDictionary,
        "soup",
        property(lambda self: FakeSoup()),
    )
    dictionary = oxford.OxfordLearnerDictionary("cart")

    assert dictionary.phonetics_br() == ("kæt", "kɑːt")
    assert dictionary.phonetic_br() == "kæt"
