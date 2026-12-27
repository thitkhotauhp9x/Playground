"""Build SAT constraints for a monotonic path through the alignment grid."""

from collections import defaultdict

from sympy import Equivalent, Or, S, Symbol
from sympy.logic.boolalg import Boolean

from app.libs.minisat import select

from .segmentation import JointMappingCandidate


def build_joint_constraints(
    candidates: list[JointMappingCandidate],
    spelling_length: int,
    phoneme_length: int,
) -> list[Boolean]:
    """Require one continuous path from (0, 0) to the final grid coordinate.

    Every selected edge consumes a non-empty spelling span and an optional
    phoneme span. Flow conservation plus cardinality constraints prevents gaps,
    overlaps, branching, and reordered alignments.

    A two-edge path from the start to the final coordinate is satisfiable:

    >>> from sympy import And, Symbol, satisfiable
    >>> first = JointMappingCandidate(
    ...     Symbol("qu_k"), "qu", "k", 0, 2, 0, 1
    ... )
    >>> second = JointMappingCandidate(
    ...     Symbol("ee_i"), "ee", "i", 2, 4, 1, 2
    ... )
    >>> constraints = build_joint_constraints([first, second], 4, 2)
    >>> len(constraints)
    5
    >>> satisfiable(And(*constraints)) is not False
    True

    An empty candidate list is unsatisfiable because no path can be formed:

    >>> build_joint_constraints([], 0, 0) == [S.false]
    True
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
        select(outgoing.get(start, []), 1),
        select(incoming.get(end, []), 1),
    ]

    for node in nodes - {start, end}:
        node_incoming = incoming.get(node, [])
        node_outgoing = outgoing.get(node, [])
        has_incoming = Or(*node_incoming) if node_incoming else S.false
        has_outgoing = Or(*node_outgoing) if node_outgoing else S.false

        constraints.append(Equivalent(has_incoming, has_outgoing))
        constraints.append(
            Or(select(node_incoming, 0), select(node_incoming, 1))
        )
        constraints.append(
            Or(select(node_outgoing, 0), select(node_outgoing, 1))
        )

    return constraints
