from collections.abc import Callable, Iterable

from langchain_core.messages import AIMessage, HumanMessage, SystemMessage
from langchain_core.output_parsers import StrOutputParser
from langchain_core.runnables import RunnableLambda
from langchain_openai import ChatOpenAI

from app.libs.playground.utils.dort import dort


def _invoke_llm(messages) -> str:
    """Create the provider client only when a caller actually invokes the model."""
    return (ChatOpenAI(model="gpt-4o-mini") | StrOutputParser()).invoke(messages)


llm = RunnableLambda(_invoke_llm)


def lst[**P, R](func: Callable[P, Iterable[R]]) -> Callable[P, list[R]]:
    return dort(lambda x: list(x))(func)


def llm_invoke[**P, R](func: Callable[P, R]) -> Callable[P, str]:
    return dort(llm.invoke)(func)


def human(func: Callable[..., str]) -> Callable[..., HumanMessage]:
    return dort(HumanMessage)(func)


def system(func: Callable[..., str]) -> Callable[..., SystemMessage]:
    return dort(SystemMessage)(func)


def ai(func: Callable[..., str]) -> Callable[..., AIMessage]:
    return dort(AIMessage)(func)


@llm_invoke
def ask(query: str) -> list[HumanMessage]:
    return [HumanMessage(query)]


@llm_invoke
def air(query: str) -> list[HumanMessage]:
    return [HumanMessage(query)]
