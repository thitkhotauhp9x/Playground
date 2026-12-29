from bs4 import BeautifulSoup

import app.libs.dictionaries.oxford_leaner_dictionary as oxford


def test_phonetics_br_returns_headword_variants_but_not_inflections(monkeypatch) -> None:
    html = """
    <div class="top-container">
      <div class="webtop">
        <div class="phons_br">
          <span class="phon">/ˈæksent/</span>
          <span class="phon">/ˈæksənt/</span>
          <span class="phon">/ˈæksent/</span>
        </div>
      </div>
      <div class="inflections">
        <div id="absorb_inflg_1">
          <span class="heading">Verb Forms</span>
          <div class="phons_br">
            <span class="phon">/əbˈzɔːbz/</span>
            <span class="phon">/əbˈzɔːbd/</span>
            <span class="phon">/əbˈzɔːbɪŋ/</span>
          </div>
        </div>
      </div>
    </div>
    """
    soup = BeautifulSoup(html, "html.parser")
    monkeypatch.setattr(
        oxford.OxfordLearnerDictionary,
        "soup",
        property(lambda self: soup),
    )
    dictionary = oxford.OxfordLearnerDictionary("accent")

    assert dictionary.phonetics_br() == ("/ˈæksent/", "/ˈæksənt/")
    assert dictionary.phonetic_br() == "/ˈæksent/"


def test_phonetics_br_does_not_fall_back_to_inflection_only_markup(
    monkeypatch,
) -> None:
    html = """
    <div class="top-container">
      <div class="inflections">
        <div class="phons_br"><span class="phon">/dɪˈklerɪŋ/</span></div>
      </div>
    </div>
    """
    soup = BeautifulSoup(html, "html.parser")
    monkeypatch.setattr(
        oxford.OxfordLearnerDictionary,
        "soup",
        property(lambda self: soup),
    )

    assert oxford.OxfordLearnerDictionary("declare").phonetics_br() == ()
