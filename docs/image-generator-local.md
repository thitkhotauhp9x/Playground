# Local raster image generator

This tool performs image synthesis locally with Hugging Face Diffusers and a model downloaded to the local machine. It does **not** call OpenAI Images API or require an API key. The default model is SD-Turbo. SDXL Base 1.0 is also supported for higher-quality text-to-image and image-to-image generation. Select a model with `--model sd-turbo|sdxl` or the GitHub Actions manual-run input.

## Requirements

- Python 3.13 or newer supported by the selected PyTorch/Diffusers wheels.
- Sufficient RAM and disk space for PyTorch and model weights.
- The first run needs internet access to download model weights. Subsequent runs use the local Hugging Face cache.
- On Apple Silicon, run natively on macOS to use PyTorch MPS acceleration. Docker Desktop runs a Linux container and does not expose Apple's MPS backend; the provided Docker image therefore uses CPU-only PyTorch.

## Run natively on macOS (recommended for Apple Silicon)

```bash
poetry install
poetry run pip install -r requirements-image-generator.txt
poetry run python -m app.libs.playground.executors.generate_image \
  "A watercolor illustration of a red panda reading under a tree" \
  --output output/images/red-panda.png --size 512x512 --format png
```

The CLI automatically selects CUDA, Apple MPS, or CPU when available. Override this with --device auto|cuda|mps|cpu.

## Run with Docker (CPU)

```bash
docker compose -f docker-compose.image-generator.yml build
docker compose -f docker-compose.image-generator.yml run --rm image-generator \
  "A watercolor illustration of a red panda reading under a tree" \
  --output /workspace/output/red-panda.png
```

The model cache is persisted under models/huggingface; generated images are written to output/images. Docker uses CPU inference. Model weights are downloaded on the first run, not during image build.

To select another compatible model:

```bash
IMAGE_MODEL="your-org/your-diffusers-model" \
  docker compose -f docker-compose.image-generator.yml run --rm image-generator \
  "A red panda in a forest" --output /workspace/output/red-panda.png
```

## Options

- Sizes: SD-Turbo supports 512x512, 768x512, 512x768; SDXL additionally supports 1024x1024, 1024x768, 768x1024.
- Formats: PNG, JPEG, WebP.
- SD-Turbo inference steps: 1–4 (default 4), guidance scale 0.0.
- SDXL inference steps: 1–50 (start with 20–30), guidance scale 7.0.
- Seed: optional integer for repeatable initial noise; omit it for a random seed.
- Negative prompts are not supported by the default SD-Turbo configuration. Its model card explicitly states that it does not use `negative_prompt` and recommends `guidance_scale=0.0`.
- Model: `--model sd-turbo|sdxl`; GitHub Actions also exposes this selection. SDXL uses `stabilityai/stable-diffusion-xl-base-1.0` under the CreativeML Open RAIL++-M license.
- Device: --device auto|cpu|cuda|mps.

Existing output files are never overwritten. SD-Turbo uses a guidance scale of 0 and up to four inference steps. SDXL uses a guidance scale of 7 and supports up to 50 steps. Different models may require model-specific generation settings. A supplied seed makes the initial random noise reproducible, but exact pixel-identical output is not guaranteed across different hardware, library versions, or numerical backends.

## CI

GitHub Actions runs unit tests with a mocked local pipeline, builds the CPU Docker image without downloading model weights, and validates the Compose configuration. CI does not need an API key or perform paid inference.