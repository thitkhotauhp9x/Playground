from sympy import And, Not, satisfiable, symbols

from app.libs.minisat import int_to_binary, select
from app.libs.minisat.number import Number, equal


def test_int_to_binary_returns_fixed_width_most_significant_bit_first() -> None:
    assert int_to_binary(2, 2) == [True, False]
    assert int_to_binary(5, 3) == [True, False, True]


def test_int_to_binary_rejects_insufficient_width() -> None:
    try:
        int_to_binary(4, 2)
    except ValueError as exc:
        assert "length must be" in str(exc)
    else:
        raise AssertionError("Expected ValueError for insufficient bit width")


def test_int_to_binary_zero_respects_requested_width() -> None:
    assert int_to_binary(0, 4) == [False, False, False, False]


def test_equal_number_to_integer() -> None:
    first, second = symbols("first second")
    number = Number([first, second])

    assert equal(number, 2) == And(first, Not(second))
    assert equal(number, [True, False]) == And(first, Not(second))
    assert equal(number, Number([first, second])) is True


def test_select_exactly_one() -> None:
    first, second, third = symbols("first second third")
    expression = select([first, second, third], 1)

    assert satisfiable(expression.subs({first: True, second: False, third: False}))
    assert not satisfiable(expression.subs({first: True, second: True, third: False}))
