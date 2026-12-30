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
    # Mirrors Oxford's actual nesting: the Verb Forms table is inside
    # .webtop, but its phonetics spans are not direct children of the
    # headword-level .phonetics span.
    html = """
    <div class="top-container">
      <div class="webtop">
        <h1 class="headword">absorb</h1>
        <span class="pos">verb</span>
        <span class="phonetics">
          <div class="phons_br">
            <span class="phon">/əbˈzɔːb/</span>
          </div>
          <div class="phons_n_am">
            <span class="phon">/əbˈzɔːrb/</span>
          </div>
        </span>
        <div class="collapse">
          <span class="unbox" unbox="verbforms">
            <span class="box_title">Verb Forms</span>
            <span class="body">
              <table class="verb_forms_table">
                <tbody>
                  <tr class="verb_form" form="root">
                    <td class="verb_form">absorb</td>
                    <td class="verb_phons">
                      <span class="phonetics">
                        <div class="phons_br">
                          <span class="phon">/əbˈzɔːb/</span>
                        </div>
                      </span>
                    </td>
                  </tr>
                  <tr class="verb_form" form="thirdps">
                    <td class="verb_form">absorbs</td>
                    <td class="verb_phons">
                      <span class="phonetics">
                        <div class="phons_br">
                          <span class="phon">/əbˈzɔːbz/</span>
                        </div>
                      </span>
                    </td>
                  </tr>
                  <tr class="verb_form" form="past">
                    <td class="verb_form">absorbed</td>
                    <td class="verb_phons">
                      <span class="phonetics">
                        <div class="phons_br">
                          <span class="phon">/əbˈzɔːbd/</span>
                        </div>
                      </span>
                    </td>
                  </tr>
                  <tr class="verb_form" form="pastpart">
                    <td class="verb_form">absorbed</td>
                    <td class="verb_phons">
                      <span class="phonetics">
                        <div class="phons_br">
                          <span class="phon">/əbˈzɔːbd/</span>
                        </div>
                      </span>
                    </td>
                  </tr>
                  <tr class="verb_form" form="prespart">
                    <td class="verb_form">absorbing</td>
                    <td class="verb_phons">
                      <span class="phonetics">
                        <div class="phons_br">
                          <span class="phon">/əbˈzɔːbɪŋ/</span>
                        </div>
                      </span>
                    </td>
                  </tr>
                </tbody>
              </table>
            </span>
          </span>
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
        <h1 class="headword">accent</h1>
        <span class="phonetics">
          <div class="phons_br">
            <span class="phon">/ˈæksent/</span>
            <span class="phon">/ˈæksənt/</span>
            <span class="phon">/ˈæksent/</span>
          </div>
        </span>
        <div class="collapse">
          <table>
            <tr><td><span class="phon">/ˈæksents/</span></td></tr>
          </table>
        </div>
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
      <div class="webtop">
        <div class="collapse">
          <table class="verb_forms_table">
            <tr><td><div class="phons_br">
              <span class="phon">/dɪˈklerɪŋ/</span>
            </div></td></tr>
          </table>
        </div>
      </div>
    </div>
    """
    _patch_soup(monkeypatch, html)

    assert oxford.OxfordLearnerDictionary("declare").phonetics_br() == ()
