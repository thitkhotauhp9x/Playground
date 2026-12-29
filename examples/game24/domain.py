from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
from itertools import combinations

from tree_of_thoughts.models import Candidate, Evaluation, ValidationResult


@dataclass(frozen=True, slots=True)
class Expression:
    literal: Fraction | None = None
    operator: str | None = None
    left: Expression | None = None
    right: Expression | None = None

    @classmethod
    def leaf(cls, value: int | Fraction) -> Expression:
        return cls(literal=Fraction(value))

    @classmethod
    def combine(cls, operator: str, left: Expression, right: Expression) -> Expression:
        return cls(operator=operator, left=left, right=right)

    def evaluate(self) -> Fraction:
        if self.literal is not None:
            return self.literal
        if self.left is None or self.right is None or self.operator is None:
            raise ValueError("Malformed expression tree")
        left, right = self.left.evaluate(), self.right.evaluate()
        if self.operator == "+":
            return left + right
        if self.operator == "-":
            return left - right
        if self.operator == "*":
            return left * right
        if self.operator == "/":
            if right == 0:
                raise ZeroDivisionError("Division by zero")
            return left / right
        raise ValueError(f"Unsupported operator: {self.operator}")

    def render(self) -> str:
        if self.literal is not None:
            if self.literal.denominator == 1:
                return str(self.literal.numerator)
            return f"({self.literal.numerator}/{self.literal.denominator})"
        if self.left is None or self.right is None or self.operator is None:
            raise ValueError("Malformed expression tree")
        return f"({self.left.render()} {self.operator} {self.right.render()})"

    def leaves(self) -> tuple[Fraction, ...]:
        if self.literal is not None:
            return (self.literal,)
        if self.left is None or self.right is None:
            raise ValueError("Malformed expression tree")
        return self.left.leaves() + self.right.leaves()


@dataclass(frozen=True, slots=True)
class Game24Problem:
    numbers: tuple[int, int, int, int]
    target: Fraction = Fraction(24)

    def __post_init__(self) -> None:
        if len(self.numbers) != 4:
            raise ValueError("Game24 requires exactly four input numbers")


@dataclass(frozen=True, slots=True)
class Game24State:
    expressions: tuple[Expression, ...]

    @property
    def terminal(self) -> bool:
        return len(self.expressions) == 1

    def display(self) -> str:
        values = (f"{item.render()} = {item.evaluate()}" for item in self.expressions)
        return "[" + ", ".join(values) + "]"


def initial_state(problem: Game24Problem) -> Game24State:
    return Game24State(tuple(Expression.leaf(number) for number in problem.numbers))


def state_key(state: Game24State) -> str:
    return "|".join(sorted(expression.render() for expression in state.expressions))


class Game24Generator:
    """Generate all pairwise arithmetic moves with exact rational values."""

    def generate(self, state: Game24State, problem: Game24Problem) -> list[Candidate[Game24State]]:
        del problem
        candidates: list[Candidate[Game24State]] = []
        seen: set[str] = set()
        for i, j in combinations(range(len(state.expressions)), 2):
            left, right = state.expressions[i], state.expressions[j]
            rest = [value for index, value in enumerate(state.expressions) if index not in (i, j)]
            operations = [
                ("+", left, right),
                ("*", left, right),
                ("-", left, right),
                ("-", right, left),
            ]
            if right.evaluate() != 0:
                operations.append(("/", left, right))
            if left.evaluate() != 0:
                operations.append(("/", right, left))
            for operator, first, second in operations:
                expression = Expression.combine(operator, first, second)
                expression.evaluate()
                next_state = Game24State(tuple(rest + [expression]))
                key = state_key(next_state)
                if key in seen:
                    continue
                seen.add(key)
                candidates.append(
                    Candidate(
                        next_state,
                        f"Combine {first.render()} {operator} {second.render()} -> {expression.render()}",
                    )
                )
        return candidates


class NeutralEvaluator:
    """Deterministic baseline that leaves candidates in generator order."""

    def evaluate(self, state: Game24State, problem: Game24Problem) -> Evaluation:
        del state, problem
        return Evaluation(0.0, "Neutral baseline; no LLM ranking applied.")


class Game24Validator:
    """Recompute the expression and verify exact use of all four input numbers."""

    def validate(self, state: Game24State, problem: Game24Problem) -> ValidationResult:
        if not state.terminal:
            return ValidationResult(False, "A solution must contain exactly one expression.")
        expression = state.expressions[0]
        try:
            actual = expression.evaluate()
        except (ValueError, ZeroDivisionError) as error:
            return ValidationResult(False, str(error))
        expected = sorted(Fraction(number) for number in problem.numbers)
        if sorted(expression.leaves()) != expected:
            return ValidationResult(False, "Each input number must be used exactly once.")
        if actual != problem.target:
            return ValidationResult(False, f"Expression evaluates to {actual}, not {problem.target}.")
        return ValidationResult(True, f"Verified exactly: {actual} = {problem.target}.")
