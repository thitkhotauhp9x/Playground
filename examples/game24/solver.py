from __future__ import annotations

from examples.game24.domain import (
    Game24Generator,
    Game24Problem,
    Game24Validator,
    NeutralEvaluator,
    initial_state,
    state_key,
)
from tree_of_thoughts.search import DepthFirstSearch


def solve_game24(numbers, *, evaluator=None, max_nodes: int = 100_000):
    problem = Game24Problem(numbers=numbers)
    search = DepthFirstSearch(
        generator=Game24Generator(),
        evaluator=evaluator or NeutralEvaluator(),
        validator=Game24Validator(),
        is_terminal=lambda state: state.terminal,
        state_key=state_key,
        max_nodes=max_nodes,
        max_depth=3,
    )
    return problem, search.solve(problem, initial_state(problem))


def solution_text(result) -> str | None:
    if result.solution is None:
        return None
    expression = result.solution.state.expressions[0]
    return f"{expression.render()} = {expression.evaluate()}"


def main() -> None:
    import argparse

    parser = argparse.ArgumentParser(description="Solve a 24 Game instance with Hybrid ToT.")
    parser.add_argument("numbers", nargs=4, type=int)
    parser.add_argument("--max-nodes", type=int, default=100_000)
    parser.add_argument("--dspy-model", help="Optional DSPy LM identifier")
    args = parser.parse_args()

    evaluator = None
    if args.dspy_model:
        try:
            import dspy
        except ImportError as error:
            raise SystemExit("DSPy is not installed.") from error
        dspy.configure(lm=dspy.LM(args.dspy_model))
        from examples.game24.dspy_evaluator import DSPyStateEvaluator

        evaluator = DSPyStateEvaluator()

    _, result = solve_game24(tuple(args.numbers), evaluator=evaluator, max_nodes=args.max_nodes)
    print(f"Stop reason: {result.stop_reason}")
    print(f"Generated nodes: {result.generated_nodes}")
    print(f"Expanded nodes: {result.expanded_nodes}")
    print(f"Solution: {solution_text(result) or 'No verified solution found.'}")


if __name__ == "__main__":
    main()
