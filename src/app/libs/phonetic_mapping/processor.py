"""Process one word through Oxford lookup and phonetic alignment."""

from dataclasses import dataclass

from app.libs.dictionaries.oxford_leaner_dictionary import OxfordLearnerDictionary

from .mapper import map_phonetic
from .reporting import format_mapping


@dataclass(frozen=True, slots=True)
class MappingResult:
    """Immutable result for one input word."""

    index: int
    word: str
    phonetic: str
    mapping: str
    error: str | None = None


def process_word(item: tuple[int, str]) -> MappingResult:
    """Look up and map one word; isolate all per-word failures in its result."""
    index, word = item
    try:
        phonetic = OxfordLearnerDictionary(word, timeout=20).phonetic_br()
        if not phonetic:
            return MappingResult(
                index=index,
                word=word,
                phonetic="Not found",
                mapping="Mapping unavailable: British phonetic not found",
            )

        mapping = format_mapping(map_phonetic(word.lower(), phonetic))
        return MappingResult(
            index=index,
            word=word,
            phonetic=phonetic,
            mapping=mapping,
        )
    except Exception as error:
        return MappingResult(
            index=index,
            word=word,
            phonetic="Lookup error",
            mapping=f"Error: {error}",
            error=f"{type(error).__name__}: {error}",
        )
