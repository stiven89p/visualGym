from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Gym, Role
from app.web.session import CSRF_COOKIE, SESSION_COOKIE
from tests.conftest import PASSWORD, make_user


async def panel_login(client: AsyncClient, email: str, password: str = PASSWORD) -> int:
    await client.get("/panel/login")
    r = await client.post(
        "/panel/login",
        data={"email": email, "password": password, "csrf_token": client.cookies[CSRF_COOKIE]},
    )
    return r.status_code


async def test_panel_redirects_to_login_without_session(client: AsyncClient, gym: Gym) -> None:
    r = await client.get("/panel/")
    assert r.status_code == 303
    assert r.headers["location"] == "/panel/login"


async def test_trainer_logs_in_and_sees_gym_code(
    client: AsyncClient, db: AsyncSession, gym: Gym
) -> None:
    await make_user(db, gym, Role.ENTRENADOR, "entrenador.demo@example.com")
    assert await panel_login(client, "entrenador.demo@example.com") == 303

    r = await client.get("/panel/socios")
    assert r.status_code == 200
    assert "DEMO01" in r.text
    assert "Gimnasio Demo" in r.text


async def test_member_cannot_enter_panel(client: AsyncClient, db: AsyncSession, gym: Gym) -> None:
    await make_user(db, gym, Role.SOCIO, "socio.demo@example.com")
    assert await panel_login(client, "socio.demo@example.com") == 400
    assert SESSION_COOKIE not in client.cookies


async def test_panel_login_wrong_password(client: AsyncClient, db: AsyncSession, gym: Gym) -> None:
    await make_user(db, gym, Role.ADMIN, "admin.demo@example.com")
    assert await panel_login(client, "admin.demo@example.com", "incorrecta") == 400


async def test_panel_login_requires_csrf_token(
    client: AsyncClient, db: AsyncSession, gym: Gym
) -> None:
    await make_user(db, gym, Role.ADMIN, "admin.demo@example.com")
    await client.get("/panel/login")
    r = await client.post(
        "/panel/login",
        data={"email": "admin.demo@example.com", "password": PASSWORD, "csrf_token": "falso"},
    )
    assert r.status_code == 403


async def test_panel_logout(client: AsyncClient, db: AsyncSession, gym: Gym) -> None:
    await make_user(db, gym, Role.ADMIN, "admin.demo@example.com")
    await panel_login(client, "admin.demo@example.com")
    r = await client.post("/panel/logout", data={"csrf_token": client.cookies[CSRF_COOKIE]})
    assert r.status_code == 303
    assert (await client.get("/panel/")).status_code == 303


async def test_panel_urls_use_https_behind_cloudfront(client: AsyncClient) -> None:
    """CloudFront → ALB llega por HTTP; con CloudFront-Forwarded-Proto los enlaces van en https."""
    r = await client.get("/panel/login", headers={"CloudFront-Forwarded-Proto": "https"})
    assert "https://test/panel/static/panel.css" in r.text
    plain = await client.get("/panel/login")
    assert "http://test/panel/static/panel.css" in plain.text
