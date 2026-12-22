import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any

from docflow_contracts.tracing import configure_tracing
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from opentelemetry.instrumentation.botocore import BotocoreInstrumentor
from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
from opentelemetry.instrumentation.sqlalchemy import SQLAlchemyInstrumentor

from app.config import get_settings
from app.db import engine
from app.errors import install_error_handlers
from app.observability import configure_logging, request_context_middleware
from app.routers import auth, documents, health, search, uploads, workspaces
from app.schemas import Problem


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    # Load the embedding model before taking traffic, not on the first search.
    await asyncio.to_thread(search.query_embedder)
    yield
    await engine.dispose()


def create_app() -> FastAPI:
    settings = get_settings()
    configure_logging(settings.log_level)

    problem: dict[int | str, dict[str, Any]] = {
        code: {"model": Problem} for code in (401, 404, 409, 422, 429)
    }
    app = FastAPI(
        title="DocFlow API",
        version="1.0.0",
        description="Upload documents in bulk; search them by keyword or meaning.",
        lifespan=lifespan,
    )
    install_error_handlers(app)
    app.middleware("http")(request_context_middleware)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "DELETE"],
        allow_headers=["Authorization", "Content-Type", "X-Workspace-Id", "Idempotency-Key"],
        expose_headers=["X-Request-Id"],
    )

    app.include_router(health.router)
    for module in (auth, workspaces, uploads, documents, search):
        app.include_router(module.router, responses=problem)

    if configure_tracing("docflow-api"):
        FastAPIInstrumentor.instrument_app(app, excluded_urls="healthz,readyz,metrics")
        SQLAlchemyInstrumentor().instrument(engine=engine.sync_engine)
        BotocoreInstrumentor().instrument()  # type: ignore[no-untyped-call]
    return app


app = create_app()
