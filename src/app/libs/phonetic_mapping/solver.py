"""Solve phonetic alignment constraints directly with SymPy."""

from collections.abc import Sequence

from sympy import And, satisfiable
from sympy.core.symbol import Symbol
from sympy.logic.boolalg import Boolean


def solve_constraints(
    constraints: Sequence[Boolean],
) -> dict[Symbol, bool] | bool:
    """Solve a Boolean constraint set using SymPy's DPLL2 implementation."""
    return satisfiable(And(*constraints), algorithm="dpll2")
