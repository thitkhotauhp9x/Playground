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
    phonetic_variant_alignments: tuple[tuple[tuple[str, str], ...], ...] = ()


def process_word(item: tuple[int, str]) -> MappingResult:
    """Look up one word and align every distinct BrE IPA variant."""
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

        variant_alignments: list[tuple[tuple[str, str], ...]] = []
        for variant in variants:
            try:
                alignment = map_phonetic(word.lower(), variant)
                variant_alignments.append(tuple(alignment or ()))
            except Exception:
                # Keep the failed variant visible without discarding other variants.
                variant_alignments.append(())

        primary_alignment = variant_alignments[0]
        return MappingResult(
            index=index,
            word=word,
            phonetic=variants[0],
            mapping=format_mapping(primary_alignment or None),
            phonetic_alignment=primary_alignment,
            phonetic_variants=variants,
            phonetic_variant_alignments=tuple(variant_alignments),
        )
    except Exception as error:
        return MappingResult(
            index=index,
            word=word,
            phonetic="Lookup error",
            mapping=f"Error: {error}",
            error=f"{type(error).__name__}: {error}",
        )
