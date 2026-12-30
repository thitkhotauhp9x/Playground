import pytest
import requests

import app.libs.dictionaries.oxford_leaner_dictionary as oxford
from app.libs.dictionaries.oxford_cache import OxfordPageCache
from app.libs.dictionaries.oxford_leaner_dictionary import OxfordLearnerDictionary


def _response(status_code: int, body: str, url: str) -> requests.Response:
    response = requests.Response()
    response.status_code = status_code
    response.url = url
    response.encoding = "utf-8"
    response._content = body.encode("utf-8")
    return response


def test_hello_phonetic_br() -> None:
    assert OxfordLearnerDictionary(word="hello").phonetic_br() == "/həˈləʊ/"


def test_http_404_is_cached_as_missing_entry(monkeypatch, tmp_path) -> None:
    response = _response(
        404, "<html>Page not found</html>",
        "https://www.oxfordlearnersdictionaries.com/definition/english/visuospatial"
    )
    error = requests.HTTPError("404 Client Error", response=response)
    calls = []

    def raise_not_found(url, timeout):
        calls.append(url)
        raise error

    cache = OxfordPageCache(tmp_path / "cache.db")
    monkeypatch.setattr(oxford, "get_oxford_cache", lambda: cache)
    monkeypatch.setattr(oxford, "request_with_retry", raise_not_found)

    assert OxfordLearnerDictionary(word="visuospatial").phonetic_br() is None
    assert OxfordLearnerDictionary(word="VISUOSPATIAL").phonetic_br() is None
    assert len(calls) == 1


def test_non_404_http_error_is_not_suppressed(monkeypatch, tmp_path) -> None:
    response = _response(503, "Unavailable", "https://example.test/word")
    error = requests.HTTPError("503 Server Error", response=response)

    def raise_unavailable(url, timeout):
        raise error

    monkeypatch.setattr(
        oxford, "get_oxford_cache",
        lambda: OxfordPageCache(tmp_path / "cache.db")
    )
    monkeypatch.setattr(oxford, "request_with_retry", raise_unavailable)
    with pytest.raises(requests.HTTPError, match="503 Server Error"):
        OxfordLearnerDictionary(word="visuospatial").phonetic_br()


def test_successful_html_response_is_cached(monkeypatch, tmp_path) -> None:
    html = """
    <div class="top-container">
      <div class="webtop">
        <h1 class="headword">hello</h1>
        <span class="phonetics">
          <div class="phons_br">
            <span class="phon">/həˈləʊ/</span>
          </div>
        </span>
        <div class="collapse">
          <span class="unbox" unbox="verbforms">
            <table class="verb_forms_table">
              <tr class="verb_form" form="thirdps">
                <td class="verb_form">hellos</td>
                <td class="verb_phons">
                  <span class="phonetics">
                    <div class="phons_br">
                      <span class="phon">/həˈləʊz/</span>
                    </div>
                  </span>
                </td>
              </tr>
            </table>
          </span>
        </div>
      </div>
    </div>
    """
    response = _response(
        200, html,
        "https://www.oxfordlearnersdictionaries.com/definition/english/hello"
    )
    calls = []

    def return_response(url, timeout):
        calls.append(url)
        return response

    cache = OxfordPageCache(tmp_path / "cache.db")
    monkeypatch.setattr(oxford, "get_oxford_cache", lambda: cache)
    monkeypatch.setattr(oxford, "request_with_retry", return_response)

    assert OxfordLearnerDictionary(word="hello").phonetic_br() == "/həˈləʊ/"
    assert OxfordLearnerDictionary(word="HELLO").phonetic_br() == "/həˈləʊ/"
    assert len(calls) == 1
