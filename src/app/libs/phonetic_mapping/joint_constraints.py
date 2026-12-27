"""Build SAT constraints for a monotonic path through the alignment grid."""

from collections import defaultdict
from itertools import combinations

from sympy import And, Equivalent, Not, Or, S, Symbol
from sympy.logic.boolalg import Boolean

from .segmentation import JointMappingCandidate


def _at_most_one(variables: list[Symbol]) -> list[Boolean]:
    return [
        Or(Not(left), Not(right))
        for left, right in combinations(variables, 2)
    ]


def _exactly_one(variables: list[Symbol]) -> Boolean:
    if not variables:
        return S.false
    return And(Or(*variables), *_at_most_one(variables))


def build_joint_constraints(
    candidates: list[JointMappingCandidate],
    spelling_length: int,
    phoneme_length: int,
) -> list[Boolean]:
    """Require one continuous path from (0, 0) to the final grid coordinate.

    Every selected edge consumes a non-empty spelling span and an optional
    phoneme span. Flow conservation plus at-most-one incoming/outgoing edge
    prevents gaps, overlaps, branching, and reordered alignments.
    """
    if not candidates:
        return [S.false]

    incoming: dict[tuple[int, int], list[Symbol]] = defaultdict(list)
    outgoing: dict[tuple[int, int], list[Symbol]] = defaultdict(list)

    for candidate in candidates:
        outgoing[candidate.start_node].append(candidate.variable)
        incoming[candidate.end_node].append(candidate.variable)

    start = (0, 0)
    end = (spelling_length, phoneme_length)
    nodes = set(incoming) | set(outgoing)
    constraints: list[Boolean] = [
        _exactly_one(outgoing.get(start, [])),
        _exactly_one(incoming.get(end, [])),
    ]

    for node in nodes - {start, end}:
        node_incoming = incoming.get(node, [])
        node_outgoing = outgoing.get(node, [])
        has_incoming = Or(*node_incoming) if node_incoming else S.false
        has_outgoing = Or(*node_outgoing) if node_outgoing else S.false

        constraints.append(Equivalent(has_incoming, has_outgoing))
        constraints.extend(_at_most_one(node_incoming))
        constraints.extend(_at_most_one(node_outgoing))

    return constraints
