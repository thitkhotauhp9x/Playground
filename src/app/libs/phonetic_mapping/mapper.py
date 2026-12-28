"""Map spelling graphemes to IPA using joint SAT segmentation and alignment."""

from .joint_constraints import build_joint_constraints
from .phonemes import normalize_ipa
from .segmentation import generate_joint_candidates
from .solver import solve_constraints


def map_phonetic(word: str, phonetic: str) -> list[tuple[str, str]] | None:
    """Jointly segment spelling and align it with normalized IPA.

    SAT selects a continuous path through spelling/IPA coordinates. None
    means no complete inventory-supported alignment exists. The public return
    shape remains compatible with existing callers.
    """
    spelling = word.lower()
    target = normalize_ipa(phonetic)

    if not spelling:
        return [] if not target else None

    candidates = generate_joint_candidates(spelling, target)
    constraints = build_joint_constraints(
        candidates,
        spelling_length=len(spelling),
        phoneme_length=len(target),
    )
    solution = solve_constraints(constraints)
    if solution is False:
        return None

    selected = [
        candidate
        for candidate in candidates
        if solution.get(candidate.variable, False)
    ]
    selected.sort(key=lambda candidate: candidate.spelling_start)

    result = [(candidate.grapheme, candidate.phoneme) for candidate in selected]
    if "".join(grapheme for grapheme, _ in result) != spelling:
        return None
    if "".join(phoneme for _, phoneme in result) != target:
        return None

    return result
