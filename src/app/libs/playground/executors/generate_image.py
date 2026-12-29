"""Generate raster images with a local Hugging Face Diffusers model.

The default backend is SD-Turbo. Model weights are downloaded once and cached locally.
No hosted image-generation API or API key is used.
"""
from __future__ import annotations

import argparse
import os
from pathlib import Path
from typing import Any

SUPPORTED_SIZES = {"512x512", "768x512", "512x768"}
SUPPORTED_FORMATS = {"png": "PNG", "jpeg": "JPEG", "webp": "WEBP"}
DEFAULT_MODEL = "stabilityai/sd-turbo"


def load_pipeline(model_id: str, device: str = "auto") -> tuple[Any, str]:
    """Load a Diffusers text-to-image pipeline on the best available device."""
    import torch
    from diffusers import AutoPipelineForText2Image

    if device == "auto":
        if torch.cuda.is_available():
            device = "cuda"
        elif hasattr(torch.backends, "mps") and torch.backends.mps.is_available():
            device = "mps"
        else:
            device = "cpu"

    dtype = torch.float16 if device in {"cuda", "mps"} else torch.float32
    pipeline = AutoPipelineForText2Image.from_pretrained(
        model_id,
        torch_dtype=dtype,
        use_safetensors=True,
    )
    pipeline.to(device)
    return pipeline, device


def generate_image(
    prompt: str,
    output: Path,
    size: str = "512x512",
    image_format: str = "png",
    model_id: str = DEFAULT_MODEL,
    device: str = "auto",
    steps: int = 4,
    seed: int | None = None,
) -> Path:
    """Generate one image locally and save it without overwriting existing files."""
    prompt = prompt.strip()
    if not prompt:
        raise ValueError("Prompt must not be empty.")
    if size not in SUPPORTED_SIZES:
        raise ValueError(f"Unsupported size {size!r}; choose from {sorted(SUPPORTED_SIZES)}.")
    if image_format not in SUPPORTED_FORMATS:
        raise ValueError(
            f"Unsupported format {image_format!r}; choose from {sorted(SUPPORTED_FORMATS)}."
        )
    if not model_id.strip():
        raise ValueError("Model ID must not be empty.")
    if not 1 <= steps <= 4:
        raise ValueError("SD-Turbo supports 1 to 4 inference steps in this CLI.")
    if seed is not None and not 0 <= seed <= (2**64 - 1):
        raise ValueError("Seed must be between 0 and 2**64 - 1.")
    if output.exists():
        raise FileExistsError(f"Refusing to overwrite existing file: {output}")

    width, height = (int(part) for part in size.split("x"))
    pipeline, resolved_device = load_pipeline(model_id, device)
    pipeline_kwargs: dict[str, Any] = {
        "prompt": prompt,
        "width": width,
        "height": height,
        "num_inference_steps": steps,
        "guidance_scale": 0.0,
    }
    if seed is not None:
        import torch

        # A CPU generator keeps seeded noise reproducible across CPU, CUDA, and MPS.
        pipeline_kwargs["generator"] = torch.Generator(device="cpu").manual_seed(seed)
    result = pipeline(**pipeline_kwargs)
    if not result.images:
        raise RuntimeError("The local diffusion pipeline returned no image.")

    image = result.images[0]
    output.parent.mkdir(parents=True, exist_ok=True)
    created = False
    try:
        with output.open("xb") as image_file:
            created = True
            image.save(image_file, format=SUPPORTED_FORMATS[image_format])
    except Exception:
        # Remove only a file created by this invocation; never touch a pre-existing file.
        if created and output.exists():
            output.unlink()
        raise
    print(f"Generated with {model_id} on {resolved_device}.")
    return output


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate a raster image with a local AI model.")
    parser.add_argument("prompt", help="Describe the image to generate")
    parser.add_argument("--output", type=Path, default=Path("generated.png"))
    parser.add_argument("--size", choices=sorted(SUPPORTED_SIZES), default="512x512")
    parser.add_argument("--format", dest="image_format", choices=sorted(SUPPORTED_FORMATS), default="png")
    parser.add_argument("--model", default=os.getenv("IMAGE_MODEL", DEFAULT_MODEL))
    parser.add_argument("--device", choices=["auto", "cpu", "cuda", "mps"], default="auto")
    parser.add_argument("--steps", type=int, default=4)
    parser.add_argument("--seed", type=int, help="Optional random seed for reproducible generation")
    args = parser.parse_args()
    saved_path = generate_image(
        args.prompt, args.output, args.size, args.image_format,
        args.model, args.device, args.steps, args.seed,
    )
    print(f"Saved image to {saved_path.resolve()}")


if __name__ == "__main__":
    main()
