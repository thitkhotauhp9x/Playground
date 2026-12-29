from dataclasses import dataclass
from functools import cached_property
from typing import Optional

from bs4 import BeautifulSoup
import requests
from requests import Response

from .oxford_cache import get_oxford_cache
from .request_control import request_with_retry


def _response_from_cache(entry) -> Response:
    """Reconstruct a requests.Response from a cached HTML response."""
    response = requests.Response()
    response.status_code = entry.status_code
    response.url = entry.final_url
    response.encoding = entry.encoding or "utf-8"
    response._content = entry.body.encode(response.encoding, errors="replace")
    response._content_consumed = True
    return response


def get_definition(word: str, timeout: int | None) -> Response:
    """Return an Oxford entry, reusing persistent HTML cache when available."""
    cache = get_oxford_cache()
    cached = cache.get(word)
    if cached is not None:
        return _response_from_cache(cached)

    url = f"https://www.oxfordlearnersdictionaries.com/definition/english/{word}"
    try:
        response = request_with_retry(url, timeout)
    except requests.HTTPError as error:
        # Oxford 404 means no entry and is eligible for short-lived negative caching.
        if error.response is None or error.response.status_code != 404:
            raise
        response = error.response

    if response.status_code in (200, 404):
        cache.put(
            word,
            body=response.text,
            status_code=response.status_code,
            final_url=response.url or url,
            encoding=response.encoding,
        )
    return response


@dataclass(frozen=True)
class OxfordLearnerDictionary:
    word: str
    timeout: Optional[int] = None

    @cached_property
    def soup(self):
        response = get_definition(self.word, self.timeout)
        return BeautifulSoup(response.text, "html.parser")

    def phonetics_br(self) -> tuple[str, ...]:
        """Return headword-level BrE IPA variants, excluding inflection forms.

        Oxford places the headword pronunciation directly inside the webtop's
        phonetics span. Verb-form pronunciations also occur inside the webtop,
        but are nested in the separate Verb Forms table. Requiring the direct
        child phonetics span excludes those inflected forms.
        """
        results = self.soup.select(
            "div.top-container div.webtop > span.phonetics "
            "> div.phons_br > span.phon"
        )
        variants = (item.get_text(strip=True) for item in results)
        return tuple(dict.fromkeys(variant for variant in variants if variant))

    def phonetic_br(self):
        """Return the primary BrE IPA variant (backward-compatible API)."""
        variants = self.phonetics_br()
        return variants[0] if variants else None

    @property
    def main_column(self):
        return self.soup.find(id="main_column")
