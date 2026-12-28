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
    """Build Boolean constraints that force candidates to form one path.

    Each candidate is a directed edge from its ``start_node`` to its
    ``end_node``. The returned list contains these constraints:

    * Exactly one candidate leaves ``(0, 0)``.
    * Exactly one candidate enters ``(spelling_length, phoneme_length)``.
    * At every intermediate node, an edge enters if and only if an edge
      leaves (flow conservation).
    * At every intermediate node, at most one candidate enters and at most
      one candidate leaves (no branching or merging).

    The intermediate-node rules allow a node to be unused (zero incoming and
    zero outgoing edges), or used by exactly one incoming and one outgoing
    edge. Together with the endpoint rules and the forward-only candidate
    edges, this describes a continuous, non-branching alignment path.

    For a path consisting of ``qu -> k`` followed by ``ee -> i``, the
    constraints require both candidates to be selected. There are two
    endpoint constraints and three constraints for the single intermediate
    node ``(2, 1)``:

    >>> from sympy import Symbol
    >>> first = JointMappingCandidate(
    ...     Symbol("qu_k"), "qu", "k", 0, 2, 0, 1
    ... )
    >>> second = JointMappingCandidate(
    ...     Symbol("ee_i"), "ee", "i", 2, 4, 1, 2
    ... )
    >>> constraints = build_joint_constraints([first, second], 4, 2)
    >>> len(constraints)
    5
    >>> assignment = {first.variable: True, second.variable: True}
    >>> all(constraint.subs(assignment) is S.true for constraint in constraints)
    True

    If the second candidate is not selected, the endpoint and flow
    conservation requirements are violated, so the assignment is rejected:

    >>> broken_assignment = {first.variable: True, second.variable: False}
    >>> any(constraint.subs(broken_assignment) is S.false for constraint in constraints)
    True

    No candidates means there is no edge leaving the start or entering the
    end, so the returned constraint is explicitly false:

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
