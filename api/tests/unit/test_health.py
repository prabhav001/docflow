import httpx
import pytest

from app.main import create_app
from app.routers.health import get_db_check


def make_client(db_up: bool) -> httpx.AsyncClient:
    app = create_app()

    async def fake_check() -> bool:
        return db_up

    app.dependency_overrides[get_db_check] = lambda: fake_check
    return httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test")


@pytest.mark.asyncio
async def test_healthz_is_always_ok():
    async with make_client(db_up=False) as client:
        resp = await client.get("/healthz")
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok"}


@pytest.mark.asyncio
async def test_readyz_ready_when_database_up():
    async with make_client(db_up=True) as client:
        resp = await client.get("/readyz")
    assert resp.status_code == 200
    assert resp.json()["database"] == "up"


@pytest.mark.asyncio
async def test_readyz_503_when_database_down():
    async with make_client(db_up=False) as client:
        resp = await client.get("/readyz")
    assert resp.status_code == 503


@pytest.mark.asyncio
async def test_request_id_is_echoed():
    async with make_client(db_up=True) as client:
        resp = await client.get("/healthz", headers={"x-request-id": "abc-123"})
    assert resp.headers["x-request-id"] == "abc-123"


@pytest.mark.asyncio
async def test_metrics_exposed():
    async with make_client(db_up=True) as client:
        await client.get("/healthz")
        resp = await client.get("/metrics")
    assert resp.status_code == 200
    assert "http_request_duration_seconds" in resp.text
