import inspect
from functools import partial
from collections.abc import Callable

from langchain_core.messages import SystemMessage

from app.libs.playground.utils.dort import dort


def test_describe_arguments() -> None:
    def add(a, b):
        return a + b

    def describe_arguments[**P, R](
        func: Callable[P, R], *args: P.args, **kwargs: P.kwargs
    ) -> str:
        lines = []
        for key, value in inspect.signature(func).bind(*args, **kwargs).arguments.items():
            lines.append(f"{key}={value}")
        return ", ".join(lines)

    assert describe_arguments(add, 3, 4) == "a=3, b=4"
    assert describe_arguments(add, a=3, b=4) == "a=3, b=4"


def test_system_decorator() -> None:
    @dort(SystemMessage)
    def goodbye() -> str:
        return "goodbye"

    goodbye_message: SystemMessage = goodbye()

    system = partial(dort, SystemMessage)

    @system()
    def hello() -> str:
        return "hello"

    hello_message: SystemMessage = hello()

    assert isinstance(goodbye_message, SystemMessage)
    assert goodbye_message.content == "goodbye"
    assert isinstance(hello_message, SystemMessage)
    assert hello_message.content == "hello"
