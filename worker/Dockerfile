# Build context: repository root (needs ../contracts).
FROM python:3.12-slim AS builder
COPY --from=ghcr.io/astral-sh/uv:0.11 /uv /bin/uv
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never
WORKDIR /src
COPY contracts/ contracts/
COPY worker/pyproject.toml worker/uv.lock worker/
WORKDIR /src/worker
RUN uv sync --frozen --no-dev --no-install-project
COPY worker/ /src/worker/

FROM python:3.12-slim AS runtime
LABEL org.opencontainers.image.source="https://github.com/prabhav001/docflow"
# Phase 5: install tesseract-ocr here and bake the embedding model into the image.
RUN useradd --uid 10001 --create-home app
WORKDIR /src/worker
COPY --from=builder --chown=10001:10001 /src /src
ENV PATH="/src/worker/.venv/bin:$PATH" PYTHONUNBUFFERED=1
USER 10001
CMD ["python", "-m", "worker.main"]
