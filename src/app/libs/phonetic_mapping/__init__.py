"""Public API for the phonetic mapping package."""

import sys

from app.libs.dictionaries.oxford_leaner_dictionary import OxfordLearnerDictionary
from app.libs.dictionaries.regex_dict import RegexDict

from .inventory import PHONEME_MAPPING
from .mapper import map_phonetic
from .phonemes import get_phonemes, normalize_ipa, tokenize_ipa
from .rendering import render_mapping_result
from .tokenizer import tokenize_spelling

__all__ = [
    "PHONEME_MAPPING",
    "get_phonemes",
    "main",
    "map_phonetic",
    "normalize_ipa",
    "render_mapping_result",
    "tokenize_ipa",
    "tokenize_spelling",
]


def main() -> None:
    """Run the existing Oxford dictionary mapping demonstration."""
    for word in RegexDict(regex="al$").find():
        try:
            dictionary = OxfordLearnerDictionary(word)
            phonetic = dictionary.phonetic_br()
            if word and phonetic:
                mapping_result = map_phonetic(word.lower(), phonetic.lower())
                print(mapping_result)
            else:
                print(word, phonetic, file=sys.stderr)
        except Exception as error:
            print(word, error, file=sys.stderr)
            raise


if __name__ == "__main__":
    main()
