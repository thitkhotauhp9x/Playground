from dataclasses import dataclass
from functools import cached_property
from typing import Optional

import requests
from bs4 import BeautifulSoup
from requests import Response

from .request_control import request_with_retry


def get_definition(word: str, timeout: int | None) -> Response:
    """Fetch an Oxford entry, treating a missing entry as a normal lookup result."""
    url = f"https://www.oxfordlearnersdictionaries.com/definition/english/{word}"
    try:
        return request_with_retry(url, timeout)
    except requests.HTTPError as error:
        # Oxford uses HTTP 404 when no dictionary entry exists. Preserve the
        # response so the parser can return None (the same as a page without IPA).
        if error.response is not None and error.response.status_code == 404:
            return error.response
        raise


@dataclass(frozen=True)
class OxfordLearnerDictionary:
    word: str
    timeout: Optional[int] = None

    @cached_property
    def soup(self):
        response = get_definition(self.word, self.timeout)
        return BeautifulSoup(response.text, "html.parser")

    def phonetic_br(self):
        results = self.soup.select("div.top-container div.phons_br span.phon")
        if results:
            return results[0].text
        return None

    @property
    def main_column(self):
        return self.soup.find(id="main_column")
