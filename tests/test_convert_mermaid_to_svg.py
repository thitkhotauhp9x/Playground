from pathlib import Path
from subprocess import CompletedProcess

import pytest

from app.libs.playground.executors import mermaid_to_svg_converter


@pytest.mark.parametrize(
    "code",
    [
        """stateDiagram-v2
    [*] --> Noun
    Noun --> Verb: "To agree"
    Noun --> Adjective: "Agreeable"
    Adjective --> Noun: "Agreeableness"
    Noun --> Adverb: "Agreeably"
    Verb --> Noun: "Agreement"
    Noun --> "Disagreement"
    "Disagreement" --> Noun: "Disagree"
"""
    ],
)
def test_convert_mermaid_to_svg(code: str, monkeypatch: pytest.MonkeyPatch) -> None:
    output_path = "output.svg"
    captured: dict[str, object] = {}

    def fake_run(command: list[str], check: bool, stderr: object) -> CompletedProcess:
        captured["command"] = command
        captured["check"] = check
        captured["stderr"] = stderr
        input_path = Path(command[2])
        assert input_path.read_text(encoding="utf-8") == code
        assert command[4] == output_path
        return CompletedProcess(command, 0, stdout="", stderr=b"")

    monkeypatch.setattr(mermaid_to_svg_converter, "run", fake_run)

    result = mermaid_to_svg_converter.convert_mermaid_to_svg(code, output_path)

    assert result.returncode == 0
    assert captured["check"] is True
