from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from app.libs.playground.executors.generate_image import generate_image


def test_generate_image_writes_decoded_bytes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import app.libs.playground.executors.generate_image as module

    client = Mock()
    client.images.generate.return_value = SimpleNamespace(
        data=[SimpleNamespace(b64_json="aGVsbG8=")]
    )
    monkeypatch.setattr(module, "OpenAI", Mock(return_value=client))
    output = tmp_path / "nested" / "picture.png"
    assert generate_image(" a red panda ", output) == output
    assert output.read_bytes() == b"hello"
    client.images.generate.assert_called_once_with(
        model="gpt-image-2.5-flare",
        prompt="a red panda",
        n=1,
        size="1024x1024",
        output_format="png",
    )


@pytest.mark.parametrize("prompt", ["", "  \n"])
def test_rejects_blank_prompt(tmp_path: Path, prompt: str) -> None:
    with pytest.raises(ValueError, match="Prompt"):
        generate_image(prompt, tmp_path / "out.png")


def test_existing_output_is_preserved(tmp_path: Path) -> None:
    output = tmp_path / "existing.png"
    output.write_bytes(b"keep")
    with pytest.raises(FileExistsError):
        generate_image("a cat", output)
    assert output.read_bytes() == b"keep"


def test_rejects_invalid_size_and_format(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="size"):
        generate_image("a cat", tmp_path / "out.png", size="10x10")
    with pytest.raises(ValueError, match="format"):
        generate_image("a cat", tmp_path / "out.png", image_format="svg")


def test_missing_payload_is_reported(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import app.libs.playground.executors.generate_image as module

    client = Mock()
    client.images.generate.return_value = SimpleNamespace(
        data=[SimpleNamespace(b64_json=None)]
    )
    monkeypatch.setattr(module, "OpenAI", Mock(return_value=client))
    with pytest.raises(RuntimeError, match="no image data"):
        generate_image("a cat", tmp_path / "out.png")
