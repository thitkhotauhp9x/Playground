from bs4 import BeautifulSoup

import app.libs.dictionaries.oxford_leaner_dictionary as oxford


def _patch_soup(monkeypatch, html: str) -> None:
    soup = BeautifulSoup(html, "html.parser")
    monkeypatch.setattr(
        oxford.OxfordLearnerDictionary,
        "soup",
        property(lambda self: soup),
    )


def test_phonetics_br_excludes_absorb_verb_forms(monkeypatch) -> None:
    html = """
    <div class="top-container">
      <div class="webtop">
        <div class="phons_br">
          <span class="phon">/əbˈzɔːb/</span>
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
    _patch_soup(monkeypatch, html)
    dictionary = oxford.OxfordLearnerDictionary("absorb")

    assert dictionary.phonetics_br() == ("/əbˈzɔːb/",)
    assert dictionary.phonetic_br() == "/əbˈzɔːb/"


def test_phonetics_br_keeps_distinct_headword_pronunciations(monkeypatch) -> None:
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
        <span class="phon">/ˈæksents/</span>
      </div>
    </div>
    """
    _patch_soup(monkeypatch, html)

    assert oxford.OxfordLearnerDictionary("accent").phonetics_br() == (
        "/ˈæksent/",
        "/ˈæksənt/",
    )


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
    _patch_soup(monkeypatch, html)

    assert oxford.OxfordLearnerDictionary("declare").phonetics_br() == ()
