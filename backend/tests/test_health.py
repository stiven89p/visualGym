from httpx import AsyncClient


async def test_health(client: AsyncClient) -> None:
    r = await client.get("/api/v1/health")
    assert r.status_code == 200
    assert r.json() == {"status": "ok", "database": "ok"}


async def test_panel_index(client: AsyncClient) -> None:
    r = await client.get("/panel/")
    assert r.status_code == 200
    assert "GYM" in r.text
