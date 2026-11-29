import pytest
from httpx import AsyncClient

from app.core.config import get_settings


async def test_health(client: AsyncClient) -> None:
    r = await client.get("/api/v1/health")
    assert r.status_code == 200
    assert r.json() == {"status": "ok", "database": "ok", "instancia": None, "zona": None}


async def test_health_reports_instance_and_zone(
    client: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(get_settings(), "instance_id", "i-0abc123")
    monkeypatch.setattr(get_settings(), "az", "us-east-1b")
    r = await client.get("/api/v1/health")
    assert r.json() == {
        "status": "ok",
        "database": "ok",
        "instancia": "i-0abc123",
        "zona": "us-east-1b",
    }
