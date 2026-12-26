"""Orchestrate spelling tokenization, candidate generation, and SAT solving."""

from .candidates import MappingCandidate, generate_candidates
from .constraints import build_constraints
from .phonemes import tokenize_ipa
from .solver import solve_constraints
from .tokenizer import tokenize_spelling


def map_phonetic(word: str, phonetic: str) -> list[tuple[str, str]] | None:
    """Align spelling graphemes with IPA chunks using SymPy's SAT solver.

    None means that no valid alignment exists. The public return shape is
    retained for compatibility with existing callers.
    """
    graphemes = tokenize_spelling(word)
    target = "".join(tokenize_ipa(phonetic))

    if not graphemes:
        return [] if not target else None

    candidates_by_grapheme = generate_candidates(graphemes, target)
    if any(not candidates for candidates in candidates_by_grapheme):
        return None

    constraints = build_constraints(candidates_by_grapheme, len(target))
    solution = solve_constraints(constraints)
    if solution is False:
        return None

    result: list[tuple[str, str]] = []
    for grapheme, candidates in zip(graphemes, candidates_by_grapheme, strict=True):
        selected: MappingCandidate | None = next(
            (
                candidate
                for candidate in candidates
                if solution.get(candidate.variable, False)
            ),
            None,
        )
        if selected is None:
            return None
        result.append((grapheme, selected.phoneme))

    return result
