from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Gym, Role
from tests.conftest import PASSWORD, login, make_user

REGISTER = {
    "codigo_gimnasio": "DEMO01",
    "nombre": "Ana Pérez",
    "email": "ana@example.com",
    "password": PASSWORD,
}


async def test_register_with_gym_code(client: AsyncClient, gym: Gym, other_gym: Gym) -> None:
    r = await client.post("/api/v1/auth/register", json=REGISTER)
    assert r.status_code == 201, r.text
    headers = {"Authorization": f"Bearer {r.json()['access_token']}"}

    me = (await client.get("/api/v1/me", headers=headers)).json()
    assert me["rol"] == "socio"
    assert me["email"] == "ana@example.com"
    assert me["gym"]["nombre"] == "Gimnasio Demo"


async def test_register_code_is_case_insensitive(client: AsyncClient, gym: Gym) -> None:
    r = await client.post("/api/v1/auth/register", json={**REGISTER, "codigo_gimnasio": " demo01 "})
    assert r.status_code == 201


async def test_register_lands_in_the_gym_of_the_code(
    client: AsyncClient, gym: Gym, other_gym: Gym
) -> None:
    r = await client.post("/api/v1/auth/register", json={**REGISTER, "codigo_gimnasio": "TITAN2"})
    headers = {"Authorization": f"Bearer {r.json()['access_token']}"}
    me = (await client.get("/api/v1/me", headers=headers)).json()
    assert me["gym"]["nombre"] == "Titan Fitness"


async def test_register_rejects_unknown_code(client: AsyncClient, gym: Gym) -> None:
    r = await client.post("/api/v1/auth/register", json={**REGISTER, "codigo_gimnasio": "NOPE99"})
    assert r.status_code == 404


async def test_register_rejects_duplicate_email(client: AsyncClient, gym: Gym) -> None:
    assert (await client.post("/api/v1/auth/register", json=REGISTER)).status_code == 201
    again = {**REGISTER, "email": "ANA@example.com"}
    assert (await client.post("/api/v1/auth/register", json=again)).status_code == 409


async def test_register_rejects_short_password(client: AsyncClient, gym: Gym) -> None:
    r = await client.post("/api/v1/auth/register", json={**REGISTER, "password": "corta"})
    assert r.status_code == 422


async def test_login_wrong_password_and_unknown_email(
    client: AsyncClient, db: AsyncSession, gym: Gym
) -> None:
    await make_user(db, gym, Role.SOCIO, "socio.demo@example.com")
    for body in (
        {"email": "socio.demo@example.com", "password": "incorrecta"},
        {"email": "nadie.demo@example.com", "password": PASSWORD},
    ):
        r = await client.post("/api/v1/auth/login", json=body)
        assert r.status_code == 401
        assert r.json()["detail"] == "Correo o contraseña incorrectos"


async def test_inactive_user_cannot_login(client: AsyncClient, db: AsyncSession, gym: Gym) -> None:
    user = await make_user(db, gym, Role.SOCIO, "baja.demo@example.com")
    user.activo = False
    await db.commit()
    r = await client.post("/api/v1/auth/login", json={"email": user.email, "password": PASSWORD})
    assert r.status_code == 401


async def test_me_requires_valid_token(client: AsyncClient, gym: Gym) -> None:
    assert (await client.get("/api/v1/me")).status_code == 401
    bad = {"Authorization": "Bearer no-es-un-token"}
    assert (await client.get("/api/v1/me", headers=bad)).status_code == 401


async def test_refresh_rotates_and_detects_reuse(
    client: AsyncClient, db: AsyncSession, gym: Gym
) -> None:
    await make_user(db, gym, Role.SOCIO, "socio.demo@example.com")
    first = (
        await client.post(
            "/api/v1/auth/login", json={"email": "socio.demo@example.com", "password": PASSWORD}
        )
    ).json()

    r = await client.post("/api/v1/auth/refresh", json={"refresh_token": first["refresh_token"]})
    assert r.status_code == 200
    second = r.json()
    assert second["refresh_token"] != first["refresh_token"]

    # El token viejo ya no sirve, y reutilizarlo cierra también la sesión nueva.
    r = await client.post("/api/v1/auth/refresh", json={"refresh_token": first["refresh_token"]})
    assert r.status_code == 401
    r = await client.post("/api/v1/auth/refresh", json={"refresh_token": second["refresh_token"]})
    assert r.status_code == 401


async def test_logout_revokes_refresh_token(
    client: AsyncClient, db: AsyncSession, gym: Gym
) -> None:
    await make_user(db, gym, Role.SOCIO, "socio.demo@example.com")
    tokens = (
        await client.post(
            "/api/v1/auth/login", json={"email": "socio.demo@example.com", "password": PASSWORD}
        )
    ).json()
    body = {"refresh_token": tokens["refresh_token"]}
    assert (await client.post("/api/v1/auth/logout", json=body)).status_code == 204
    assert (await client.post("/api/v1/auth/refresh", json=body)).status_code == 401


async def test_role_guard_and_gym_isolation(
    client: AsyncClient, db: AsyncSession, gym: Gym, other_gym: Gym
) -> None:
    await make_user(db, gym, Role.SOCIO, "socio.demo@example.com")
    await make_user(db, gym, Role.ADMIN, "admin.demo@example.com")
    await make_user(db, other_gym, Role.ENTRENADOR, "entrenador.titan@example.com")

    # Un socio no puede ver el código del gimnasio.
    r = await client.get("/api/v1/gym", headers=await login(client, "socio.demo@example.com"))
    assert r.status_code == 403

    # Cada miembro del personal ve solo su propio gimnasio.
    r = await client.get("/api/v1/gym", headers=await login(client, "admin.demo@example.com"))
    assert r.status_code == 200
    assert r.json()["codigo"] == "DEMO01"
    r = await client.get("/api/v1/gym", headers=await login(client, "entrenador.titan@example.com"))
    assert r.json()["codigo"] == "TITAN2"


async def test_public_branding_by_code(client: AsyncClient, gym: Gym) -> None:
    r = await client.get("/api/v1/gyms/by-code/demo01")
    assert r.status_code == 200
    assert r.json() == {"nombre": "Gimnasio Demo", "logo_url": None, "color_acento": "#C6F24E"}
    assert (await client.get("/api/v1/gyms/by-code/NOPE99")).status_code == 404
