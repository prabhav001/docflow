import logging
import time
import uuid
from collections.abc import Awaitable, Callable
from typing import Any

import structlog
from fastapi import Request, Response
from opentelemetry import trace
from prometheus_client import Histogram
from structlog.typing import EventDict

from app.errors import problem_response

REQUEST_DURATION = Histogram(
    "http_request_duration_seconds",
    "HTTP request duration",
    ["method", "route", "status"],
)


def add_trace_id(_logger: Any, _method: str, event: EventDict) -> EventDict:
    context = trace.get_current_span().get_span_context()
    if context.is_valid:
        event["trace_id"] = format(context.trace_id, "032x")
    return event


def configure_logging(level: str) -> None:
    """JSON logs to stdout, with contextvars (request_id, ...) merged into every line."""
    logging.basicConfig(format="%(message)s", level=level)
    structlog.configure(
        processors=[
            structlog.contextvars.merge_contextvars,
            structlog.processors.add_log_level,
            add_trace_id,
            structlog.processors.TimeStamper(fmt="iso", utc=True),
            structlog.processors.format_exc_info,
            structlog.processors.JSONRenderer(),
        ],
        wrapper_class=structlog.make_filtering_bound_logger(logging.getLevelName(level)),
    )


async def request_context_middleware(
    request: Request, call_next: Callable[[Request], Awaitable[Response]]
) -> Response:
    """Attach a request id to logs and the response; record request duration."""
    request_id = request.headers.get("x-request-id") or str(uuid.uuid4())
    structlog.contextvars.clear_contextvars()
    structlog.contextvars.bind_contextvars(request_id=request_id)
    request.state.request_id = request_id

    start = time.perf_counter()
    try:
        response = await call_next(request)
    except Exception:
        structlog.get_logger().exception("request.unhandled_error")
        response = problem_response(request, 500, "internal_error", "Internal server error")
    elapsed = time.perf_counter() - start

    route = request.scope.get("route")
    route_path = getattr(route, "path", "unmatched")
    REQUEST_DURATION.labels(request.method, route_path, str(response.status_code)).observe(elapsed)
    response.headers["x-request-id"] = request_id
    return response
