# Local raster image generator

This CLI runs locally and writes raster files to your machine. Image synthesis itself uses the OpenAI Images API, so an internet connection and `OPENAI_API_KEY` are required.

## Poetry

```bash
export OPENAI_API_KEY="..."
poetry install
poetry run python -m app.libs.playground.executors.generate_image \
  "A watercolor illustration of a red panda reading under a tree" \
  --output output/images/red-panda.png --size 1024x1024 --format png
```

Sizes: `1024x1024`, `1536x1024`, `1024x1536`. Formats: PNG, JPEG, WebP. Existing output files are not overwritten.

## Docker

```bash
export OPENAI_API_KEY="..."
docker compose -f docker-compose.image-generator.yml build
docker compose -f docker-compose.image-generator.yml run --rm image-generator \
  "A watercolor illustration of a red panda reading under a tree" \
  --output /workspace/output/red-panda.png
```

The host directory `output/images` is mounted at `/workspace/output`. The API key is supplied at runtime, never baked into the image.

## CI

The dedicated GitHub Actions workflow runs unit tests with a mocked OpenAI client, builds the Docker image without pushing it to a registry, and validates Compose. No paid image API call or API key is required in CI.
