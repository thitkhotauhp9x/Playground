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



def test_seed_is_passed_to_pipeline_as_cpu_generator(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import sys
    import app.libs.playground.executors.generate_image as module

    generator = Mock()
    generator.manual_seed.return_value = "seeded-generator"
    torch = SimpleNamespace(Generator=Mock(return_value=generator))
    monkeypatch.setitem(sys.modules, "torch", torch)

    pipeline = Mock(return_value=SimpleNamespace(images=[]))
    monkeypatch.setattr(module, "load_pipeline", Mock(return_value=(pipeline, "cpu")))

    with pytest.raises(RuntimeError, match="no image"):
        generate_image("a cat", tmp_path / "out.png", seed=1234)

    torch.Generator.assert_called_once_with(device="cpu")
    generator.manual_seed.assert_called_once_with(1234)
    assert pipeline.call_args.kwargs["generator"] == "seeded-generator"


@pytest.mark.parametrize("seed", [-1, 2**64])
def test_rejects_invalid_seed(tmp_path: Path, seed: int) -> None:
    with pytest.raises(ValueError, match="Seed"):
        generate_image("a cat", tmp_path / "out.png", seed=seed)


def test_reference_image_uses_image_to_image_pipeline(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import app.libs.playground.executors.generate_image as module
    from PIL import Image

    reference = tmp_path / "reference.png"
    Image.new("RGB", (640, 480), color="blue").save(reference)
    generated = Image.new("RGB", (512, 512), color="red")
    pipeline = Mock(return_value=SimpleNamespace(images=[generated]))
    loader = Mock(return_value=(pipeline, "cpu"))
    monkeypatch.setattr(module, "load_pipeline", loader)
    output = tmp_path / "result.png"

    generate_image(
        "make it cinematic", output, size="512x512",
        steps=4, reference_image=reference, strength=0.5,
    )

    loader.assert_called_once_with(
        module.DEFAULT_MODEL, "auto", image_to_image=True
    )
    kwargs = pipeline.call_args.kwargs
    assert kwargs["prompt"] == "make it cinematic"
    assert kwargs["strength"] == 0.5
    assert kwargs["num_inference_steps"] == 4
    assert kwargs["guidance_scale"] == 0.0
    assert kwargs["image"].size == (512, 512)


def test_rejects_invalid_image_to_image_strength(tmp_path: Path) -> None:
    from PIL import Image

    reference = tmp_path / "reference.png"
    Image.new("RGB", (32, 32)).save(reference)
    with pytest.raises(ValueError, match="(?i)strength"):
        generate_image(
            "a landscape", tmp_path / "out.png",
            reference_image=reference, strength=0.0,
        )
    with pytest.raises(ValueError, match="steps multiplied"):
        generate_image(
            "a landscape", tmp_path / "out.png",
            steps=1, reference_image=reference, strength=0.5,
        )


def test_rejects_missing_reference_image(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError, match="Reference image"):
        generate_image(
            "a landscape", tmp_path / "out.png",
            reference_image=tmp_path / "missing.png",
        )



def test_sdxl_uses_model_specific_guidance_and_steps(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import app.libs.playground.executors.generate_image as module
    from PIL import Image

    pipeline = Mock(return_value=SimpleNamespace(images=[Image.new("RGB", (1024, 1024))]))
    loader = Mock(return_value=(pipeline, "cpu"))
    monkeypatch.setattr(module, "load_pipeline", loader)

    generate_image(
        "a detailed portrait",
        tmp_path / "sdxl.png",
        size="1024x1024",
        model_id="sdxl",
        steps=30,
    )

    loader.assert_called_once_with(
        "stabilityai/stable-diffusion-xl-base-1.0", "auto", image_to_image=False
    )
    assert pipeline.call_args.kwargs["num_inference_steps"] == 30
    assert pipeline.call_args.kwargs["guidance_scale"] == 7.0


def test_sdxl_image_to_image_accepts_more_than_four_steps(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import app.libs.playground.executors.generate_image as module
    from PIL import Image

    reference = tmp_path / "reference.png"
    Image.new("RGB", (1024, 1024)).save(reference)
    pipeline = Mock(return_value=SimpleNamespace(images=[Image.new("RGB", (1024, 1024))]))
    monkeypatch.setattr(module, "load_pipeline", Mock(return_value=(pipeline, "cpu")))

    generate_image(
        "edit image",
        tmp_path / "result.png",
        size="1024x1024",
        model_id="sdxl",
        steps=30,
        reference_image=reference,
        strength=0.5,
    )

    assert pipeline.call_args.kwargs["num_inference_steps"] == 30
    assert pipeline.call_args.kwargs["guidance_scale"] == 7.0


def test_rejects_sdxl_size_for_sd_turbo(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="Unsupported size"):
        generate_image("a cat", tmp_path / "out.png", size="1024x1024")


def test_rejects_unknown_model(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="Unsupported model"):
        generate_image("a cat", tmp_path / "out.png", model_id="unknown/model")
