"""Build SymPy Boolean constraints for phonetic alignment candidates."""

from itertools import combinations

from sympy import And, Not, Or, S, Symbol
from sympy.logic.boolalg import Boolean

from .candidates import MappingCandidate


def _exactly_one(variables: list[Symbol]) -> Boolean:
    """Return a SymPy expression requiring exactly one variable to be true."""
    if not variables:
        return S.false

    at_least_one = Or(*variables)
    at_most_one = [
        Or(Not(left), Not(right))
        for left, right in combinations(variables, 2)
    ]
    return And(at_least_one, *at_most_one)


def build_constraints(
    candidates_by_grapheme: list[list[MappingCandidate]],
    target_length: int,
) -> list[Boolean]:
    """Build exactly-one, boundary, and adjacency constraints.

    Each grapheme selects one candidate. The first selected span starts at zero,
    the last ends at the target boundary, and adjacent spans are contiguous.
    """
    if not candidates_by_grapheme:
        return []

    constraints: list[Boolean] = []

    for candidates in candidates_by_grapheme:
        constraints.append(
            _exactly_one([candidate.variable for candidate in candidates])
        )

    for index, candidates in enumerate(candidates_by_grapheme):
        for candidate in candidates:
            if index == 0 and candidate.start != 0:
                constraints.append(Not(candidate.variable))
            if index == len(candidates_by_grapheme) - 1 and candidate.end != target_length:
                constraints.append(Not(candidate.variable))

        if index == 0:
            continue

        previous_candidates = candidates_by_grapheme[index - 1]
        for previous in previous_candidates:
            for current in candidates:
                if previous.end != current.start:
                    constraints.append(
                        Or(Not(previous.variable), Not(current.variable))
                    )

    return constraints
