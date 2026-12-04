# Build context: repository root (needs ../contracts).
# Pin the base images by digest before deploying (see Platform Infrastructure guide, Phase 0).
FROM python:3.15-slim AS builder
COPY --from=ghcr.io/astral-sh/uv:0.11 /uv /bin/uv
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never
WORKDIR /src
COPY contracts/ contracts/
COPY api/pyproject.toml api/uv.lock api/
WORKDIR /src/api
RUN uv sync --frozen --no-dev --no-install-project
COPY api/ /src/api/

FROM python:3.15-slim AS runtime
LABEL org.opencontainers.image.source="https://github.com/prabhav001/docflow"
RUN useradd --uid 10001 --create-home app
WORKDIR /src/api
COPY --from=builder --chown=10001:10001 /src /src
ENV PATH="/src/api/.venv/bin:$PATH" PYTHONUNBUFFERED=1
USER 10001
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=3s CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/healthz')"
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--proxy-headers"]
