"""Generate raster images locally with Hugging Face Diffusers."""
from __future__ import annotations

import argparse
import os
from pathlib import Path
from typing import Any

SUPPORTED_SIZES = {"512x512", "768x512", "512x768", "1024x1024", "1024x768", "768x1024"}
SUPPORTED_FORMATS = {"png": "PNG", "jpeg": "JPEG", "webp": "WEBP"}
MODEL_PROFILES = {
    "sd-turbo": {
        "model_id": "stabilityai/sd-turbo",
        "max_steps": 4,
        "guidance_scale": profile["guidance_scale"],
        "sizes": {"512x512", "768x512", "512x768"},
    },
    "sdxl": {
        "model_id": "stabilityai/stable-diffusion-xl-base-1.0",
        "max_steps": 50,
        "guidance_scale": 7.0,
        "sizes": {"512x512", "768x512", "512x768", "1024x1024", "1024x768", "768x1024"},
    },
}
DEFAULT_MODEL = "stabilityai/sd-turbo"


def resolve_model_profile(model_id: str) -> dict[str, Any]:
    """Resolve a supported model alias or Hugging Face model ID."""
    for profile in MODEL_PROFILES.values():
        if model_id == profile["model_id"]:
            return profile
    if model_id in MODEL_PROFILES:
        return MODEL_PROFILES[model_id]
    raise ValueError(f"Unsupported model {model_id!r}; choose from {sorted(MODEL_PROFILES)}.")


def load_pipeline(
    model_id: str, device: str = "auto", image_to_image: bool = False
) -> tuple[Any, str]:
    """Load the appropriate Diffusers pipeline on the best available device."""
    import torch
    from diffusers import AutoPipelineForImage2Image, AutoPipelineForText2Image

    if device == "auto":
        if torch.cuda.is_available():
            device = "cuda"
        elif hasattr(torch.backends, "mps") and torch.backends.mps.is_available():
            device = "mps"
        else:
            device = "cpu"

    dtype = torch.float16 if device in {"cuda", "mps"} else torch.float32
    pipeline_class = AutoPipelineForImage2Image if image_to_image else AutoPipelineForText2Image
    pipeline = pipeline_class.from_pretrained(
        model_id, torch_dtype=dtype, use_safetensors=True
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
    reference_image: Path | None = None,
    strength: float = 0.5,
) -> Path:
    """Generate an image, optionally conditioned on a reference image."""
    prompt = prompt.strip()
    if not prompt:
        raise ValueError("Prompt must not be empty.")
    profile = resolve_model_profile(model_id)
    if size not in profile["sizes"]:
        raise ValueError(f"Unsupported size {size!r} for {model_id!r}; choose from {sorted(profile["sizes"])}.")
    if image_format not in SUPPORTED_FORMATS:
        raise ValueError(
            f"Unsupported format {image_format!r}; choose from {sorted(SUPPORTED_FORMATS)}."
        )
    if not model_id.strip():
        raise ValueError("Model ID must not be empty.")
    if not 1 <= steps <= profile["max_steps"]:
        raise ValueError(f"Model {model_id!r} supports 1 to {profile["max_steps"]} inference steps.")
    if seed is not None and not 0 <= seed <= (2**64 - 1):
        raise ValueError("Seed must be between 0 and 2**64 - 1.")
    if reference_image is not None:
        if not reference_image.is_file():
            raise FileNotFoundError(f"Reference image does not exist: {reference_image}")
        if not 0.0 < strength <= 1.0:
            raise ValueError("Strength must be greater than 0 and at most 1.")
        if model_id in {"sd-turbo", "stabilityai/sd-turbo"} and steps * strength < 1.0:
            raise ValueError(
                "For SD-Turbo, inference steps multiplied by strength must be at least 1."
            )
    if output.exists():
        raise FileExistsError(f"Refusing to overwrite existing file: {output}")

    from PIL import Image, ImageOps

    width, height = (int(part) for part in size.split("x"))
    init_image = None
    if reference_image is not None:
        with Image.open(reference_image) as source:
            init_image = ImageOps.fit(
                source.convert("RGB"), (width, height), method=Image.Resampling.LANCZOS
            )

    pipeline, resolved_device = load_pipeline(
        profile["model_id"], device, image_to_image=reference_image is not None
    )
    pipeline_kwargs: dict[str, Any] = {
        "prompt": prompt,
        "num_inference_steps": steps,
        "guidance_scale": 0.0,
    }
    if init_image is None:
        pipeline_kwargs.update(width=width, height=height)
    else:
        pipeline_kwargs.update(image=init_image, strength=strength)
    if seed is not None:
        import torch

        # A CPU generator keeps seeded initial noise reproducible across devices.
        pipeline_kwargs["generator"] = torch.Generator(device="cpu").manual_seed(seed)

    result = pipeline(**pipeline_kwargs)
    if not result.images:
        raise RuntimeError("The local diffusion pipeline returned no image.")

    output.parent.mkdir(parents=True, exist_ok=True)
    created = False
    try:
        with output.open("xb") as image_file:
            created = True
            result.images[0].save(image_file, format=SUPPORTED_FORMATS[image_format])
    except Exception:
        if created and output.exists():
            output.unlink()
        raise
    mode = "image-to-image" if reference_image is not None else "text-to-image"
    print(f"Generated with {model_id} on {resolved_device} ({mode}).")
    return output


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate a raster image with a local AI model.")
    parser.add_argument("prompt", help="Describe the image to generate")
    parser.add_argument("--output", type=Path, default=Path("generated.png"))
    parser.add_argument("--size", choices=sorted(SUPPORTED_SIZES), default="512x512")
    parser.add_argument("--format", dest="image_format", choices=sorted(SUPPORTED_FORMATS), default="png")
    parser.add_argument("--model", choices=sorted(MODEL_PROFILES), default=os.getenv("IMAGE_MODEL", "sd-turbo"))
    parser.add_argument("--device", choices=["auto", "cpu", "cuda", "mps"], default="auto")
    parser.add_argument("--steps", type=int, default=4)
    parser.add_argument("--seed", type=int, help="Optional random seed")
    parser.add_argument("--image", type=Path, help="Optional local reference image")
    parser.add_argument("--strength", type=float, default=0.5, help="Image-to-image strength (0, 1]")
    args = parser.parse_args()
    saved_path = generate_image(
        args.prompt, args.output, args.size, args.image_format,
        MODEL_PROFILES[args.model]["model_id"], args.device, args.steps, args.seed, args.image, args.strength,
    )
    print(f"Saved image to {saved_path.resolve()}")


if __name__ == "__main__":
    main()
