"""Generate all inventory-backed spelling/IPA spans without greedy tokenization."""

from dataclasses import dataclass

from sympy import Symbol

from .inventory import PHONEME_MAPPING


@dataclass(frozen=True)
class JointMappingCandidate:
    """A directed edge between spelling/IPA coordinates in the alignment grid."""

    variable: Symbol
    grapheme: str
    phoneme: str
    spelling_start: int
    spelling_end: int
    phoneme_start: int
    phoneme_end: int

    @property
    def start_node(self) -> tuple[int, int]:
        return (self.spelling_start, self.phoneme_start)

    @property
    def end_node(self) -> tuple[int, int]:
        return (self.spelling_end, self.phoneme_end)


def generate_joint_candidates(
    spelling: str,
    target: str,
) -> list[JointMappingCandidate]:
    """Generate every inventory-supported contiguous span pair.

    No spelling or IPA tokenizer is run first. Candidate edges always advance
    the spelling offset; the IPA offset may remain unchanged for silent
    graphemes whose inventory choice is the empty string.
    """
    spelling = spelling.lower()
    candidates: list[JointMappingCandidate] = []
    candidate_index = 0

    for spelling_start in range(len(spelling)):
        matching_graphemes = [
            (grapheme, choices)
            for grapheme, choices in PHONEME_MAPPING.items()
            if spelling.startswith(grapheme, spelling_start)
        ]
        if not matching_graphemes:
            raise ValueError(
                "No phoneme candidates configured for letter "
                f"{spelling[spelling_start]!r}"
            )

        for grapheme, phoneme_choices in matching_graphemes:

            spelling_end = spelling_start + len(grapheme)
            for phoneme in phoneme_choices:
                for phoneme_start in range(len(target) + 1):
                    if not target.startswith(phoneme, phoneme_start):
                        continue

                    phoneme_end = phoneme_start + len(phoneme)
                    candidates.append(
                        JointMappingCandidate(
                            variable=Symbol(f"joint_map_{candidate_index}"),
                            grapheme=grapheme,
                            phoneme=phoneme,
                            spelling_start=spelling_start,
                            spelling_end=spelling_end,
                            phoneme_start=phoneme_start,
                            phoneme_end=phoneme_end,
                        )
                    )
                    candidate_index += 1

    return candidates
