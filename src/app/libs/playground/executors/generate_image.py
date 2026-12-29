"""Generate raster images locally from prompts using the OpenAI Images API.

Usage:
    export OPENAI_API_KEY="..."
    poetry run python -m app.libs.playground.executors.generate_image \
        "A red panda reading under a tree" --output output/images/red-panda.png
"""
from __future__ import annotations

import argparse
import base64
from pathlib import Path

from openai import OpenAI

SUPPORTED_SIZES = {"1024x1024", "1536x1024", "1024x1536"}
SUPPORTED_FORMATS = {"png", "jpeg", "webp"}


def generate_image(
    prompt: str,
    output: Path,
    size: str = "1024x1024",
    image_format: str = "png",
) -> Path:
    """Generate one raster image and save it without overwriting existing files."""
    prompt = prompt.strip()
    if not prompt:
        raise ValueError("Prompt must not be empty.")
    if size not in SUPPORTED_SIZES:
        raise ValueError(f"Unsupported size {size!r}; choose from {sorted(SUPPORTED_SIZES)}.")
    if image_format not in SUPPORTED_FORMATS:
        raise ValueError(
            f"Unsupported format {image_format!r}; choose from {sorted(SUPPORTED_FORMATS)}."
        )
    if output.exists():
        raise FileExistsError(f"Refusing to overwrite existing file: {output}")

    client = OpenAI()
    result = client.images.generate(
        model="gpt-image-2.5-flare",
        prompt=prompt,
        n=1,
        size=size,
        output_format=image_format,
    )
    image_data = result.data[0].b64_json
    if not image_data:
        raise RuntimeError("The image API returned no image data.")

    image_bytes = base64.b64decode(image_data, validate=True)
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("xb") as image_file:
        image_file.write(image_bytes)
    return output


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate a raster image from a text prompt.")
    parser.add_argument("prompt", help="Describe the image to generate")
    parser.add_argument("--output", type=Path, default=Path("generated.png"))
    parser.add_argument("--size", choices=sorted(SUPPORTED_SIZES), default="1024x1024")
    parser.add_argument("--format", dest="image_format", choices=sorted(SUPPORTED_FORMATS), default="png")
    args = parser.parse_args()
    saved_path = generate_image(args.prompt, args.output, args.size, args.image_format)
    print(f"Saved image to {saved_path.resolve()}")


if __name__ == "__main__":
    main()
