import pytest
import requests

import app.libs.dictionaries.oxford_leaner_dictionary as oxford
from app.libs.dictionaries.oxford_leaner_dictionary import OxfordLearnerDictionary


def test_hello_phonetic_br() -> None:
    dictionary = OxfordLearnerDictionary(word="hello")
    assert dictionary.phonetic_br() == "/həˈləʊ/"


def test_http_404_is_treated_as_missing_dictionary_entry(monkeypatch) -> None:
    response = requests.Response()
    response.status_code = 404
    response.url = (
        "https://www.oxfordlearnersdictionaries.com/definition/english/visuospatial"
    )
    response._content = b"<html><body>Page not found</body></html>"
    error = requests.HTTPError("404 Client Error", response=response)

    def raise_not_found(url, timeout):
        raise error

    monkeypatch.setattr(oxford, "request_with_retry", raise_not_found)

    dictionary = OxfordLearnerDictionary(word="visuospatial", timeout=20)

    assert dictionary.phonetic_br() is None


def test_non_404_http_error_is_not_suppressed(monkeypatch) -> None:
    response = requests.Response()
    response.status_code = 503
    error = requests.HTTPError("503 Server Error", response=response)

    def raise_unavailable(url, timeout):
        raise error

    monkeypatch.setattr(oxford, "request_with_retry", raise_unavailable)

    with pytest.raises(requests.HTTPError, match="503 Server Error"):
        OxfordLearnerDictionary(word="visuospatial", timeout=20).phonetic_br()
