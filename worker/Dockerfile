# Build context: repository root (needs ../contracts).
FROM python:3.12-slim AS builder
COPY --from=ghcr.io/astral-sh/uv:0.11 /uv /bin/uv
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never
WORKDIR /src
COPY contracts/ contracts/
COPY worker/pyproject.toml worker/uv.lock worker/
WORKDIR /src/worker
RUN uv sync --frozen --no-dev --no-install-project
# Bake the embedding model in, so containers start without network access.
RUN FASTEMBED_CACHE_PATH=/opt/models .venv/bin/python -c \
    "from fastembed import TextEmbedding; TextEmbedding('sentence-transformers/all-MiniLM-L6-v2')"
COPY worker/ /src/worker/

FROM python:3.12-slim AS runtime
LABEL org.opencontainers.image.source="https://github.com/prabhav001/docflow"
RUN apt-get update \
    && apt-get install -y --no-install-recommends tesseract-ocr tesseract-ocr-eng \
    && rm -rf /var/lib/apt/lists/*
RUN useradd --uid 10001 --create-home app
WORKDIR /src/worker
COPY --from=builder --chown=10001:10001 /src /src
COPY --from=builder --chown=10001:10001 /opt/models /opt/models
ENV PATH="/src/worker/.venv/bin:$PATH" PYTHONUNBUFFERED=1 FASTEMBED_CACHE_PATH=/opt/models \
    OMP_THREAD_LIMIT=1
USER 10001
CMD ["python", "-m", "worker.main"]
