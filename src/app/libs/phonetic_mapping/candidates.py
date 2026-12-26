"""Generate possible grapheme-to-phoneme alignment edges."""

from dataclasses import dataclass

from sympy import Symbol

from .inventory import PHONEME_MAPPING


@dataclass(frozen=True)
class MappingCandidate:
    """One possible grapheme mapping to a contiguous IPA string span."""

    variable: Symbol
    grapheme: str
    phoneme: str
    grapheme_index: int
    choice_index: int
    start: int
    end: int


def generate_candidates(
    graphemes: list[str],
    target: str,
) -> list[list[MappingCandidate]]:
    """Generate inventory-supported matches at every target position.

    Offsets are measured in the normalized IPA string, preserving the previous
    engine's alignment model rather than changing it during this refactor.
    """
    candidates_by_grapheme: list[list[MappingCandidate]] = []

    for grapheme_index, grapheme in enumerate(graphemes):
        choices = PHONEME_MAPPING.get(grapheme)
        if choices is None:
            raise ValueError(
                f"No phoneme candidates configured for grapheme {grapheme!r}"
            )

        grapheme_candidates: list[MappingCandidate] = []
        for choice_index, phoneme in enumerate(choices):
            for start in range(len(target) + 1):
                end = start + len(phoneme)
                if end <= len(target) and target[start:end] == phoneme:
                    variable = Symbol(f"map_{grapheme_index}_{choice_index}_{start}")
                    grapheme_candidates.append(
                        MappingCandidate(
                            variable=variable,
                            grapheme=grapheme,
                            phoneme=phoneme,
                            grapheme_index=grapheme_index,
                            choice_index=choice_index,
                            start=start,
                            end=end,
                        )
                    )
        candidates_by_grapheme.append(grapheme_candidates)

    return candidates_by_grapheme
