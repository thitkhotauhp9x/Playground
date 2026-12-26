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
    phonetic_alignment: tuple[tuple[str, str], ...] = ()
    phonetic_variants: tuple[str, ...] = ()


def process_word(item: tuple[int, str]) -> MappingResult:
    """Look up and map one word; isolate all per-word failures in its result."""
    index, word = item
    try:
        dictionary = OxfordLearnerDictionary(word, timeout=20)
        variants = tuple(dict.fromkeys(dictionary.phonetics_br()))
        if not variants:
            return MappingResult(
                index=index,
                word=word,
                phonetic="Not found",
                mapping="Mapping unavailable: British phonetic not found",
            )

        primary_ipa = variants[0]
        alignment = map_phonetic(word.lower(), primary_ipa)
        mapping = format_mapping(alignment)
        return MappingResult(
            index=index,
            word=word,
            phonetic=primary_ipa,
            mapping=mapping,
            phonetic_alignment=tuple(alignment or ()),
            phonetic_variants=variants,
        )
    except Exception as error:
        return MappingResult(
            index=index,
            word=word,
            phonetic="Lookup error",
            mapping=f"Error: {error}",
            error=f"{type(error).__name__}: {error}",
        )
