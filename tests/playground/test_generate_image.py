from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from app.libs.playground.executors.generate_image import generate_image


def test_generate_image_uses_local_pipeline_and_saves_image(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import app.libs.playground.executors.generate_image as module
    from PIL import Image

    image = Image.new("RGB", (16, 16), color="red")
    pipeline = Mock(return_value=SimpleNamespace(images=[image]))
    monkeypatch.setattr(module, "load_pipeline", Mock(return_value=(pipeline, "cpu")))
    output = tmp_path / "nested" / "picture.png"

    assert generate_image(" a red panda ", output) == output
    with Image.open(output) as saved:
        assert saved.format == "PNG"
        assert saved.size == (16, 16)
    pipeline.assert_called_once_with(
        prompt="a red panda",
        width=512,
        height=512,
        num_inference_steps=4,
        guidance_scale=0.0,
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


def test_rejects_invalid_size_format_and_steps(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="size"):
        generate_image("a cat", tmp_path / "out.png", size="10x10")
    with pytest.raises(ValueError, match="format"):
        generate_image("a cat", tmp_path / "out.png", image_format="svg")
    with pytest.raises(ValueError, match="steps"):
        generate_image("a cat", tmp_path / "out.png", steps=8)


def test_missing_pipeline_image_is_reported(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import app.libs.playground.executors.generate_image as module

    monkeypatch.setattr(
        module, "load_pipeline", Mock(return_value=(Mock(return_value=SimpleNamespace(images=[])), "cpu"))
    )
    with pytest.raises(RuntimeError, match="no image"):
        generate_image("a cat", tmp_path / "out.png")
