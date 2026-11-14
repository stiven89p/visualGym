"""Panel: Resumen y Socios del administrador, avisos, adherencia en «Mis socios»."""

import uuid
from datetime import UTC, datetime, timedelta

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Gym, Plan, Role, User, WorkoutSession
from app.services import training
from app.web.session import CSRF_COOKIE
from tests.conftest import make_user
from tests.test_panel import panel_login


async def session_days_ago(db: AsyncSession, user: User, days: float) -> None:
    start = datetime.now(UTC) - timedelta(days=days)
    db.add(WorkoutSession(id=uuid.uuid4(), socio_id=user.id, iniciada_en=start, terminada_en=start))
    await db.commit()


@pytest.fixture
async def plan(db: AsyncSession, gym: Gym) -> Plan:
    coach = await make_user(db, gym, Role.ENTRENADOR, "entrenador.demo@example.com")
    return await training.create_plan(
        db, gym.id, creado_por=coach.id, nombre="Fuerza", sesiones_por_semana=3
    )


@pytest.fixture
async def members(db: AsyncSession, gym: Gym, plan: Plan) -> dict[str, User]:
    """Un socio que vino hoy, uno que lleva 15 días sin venir y uno sin plan."""
    users = {}
    for key in ("hoy", "lejos", "sinplan"):
        user = await make_user(db, gym, Role.SOCIO, f"{key}@example.com")
        user.creado_en = datetime.now(UTC) - timedelta(days=60)
        users[key] = user
    await db.commit()
    for key in ("hoy", "lejos"):
        await training.assign_plan(db, gym.id, plan.id, users[key].id)
    await session_days_ago(db, users["hoy"], 0)
    await session_days_ago(db, users["lejos"], 15)
    return users


@pytest.fixture
async def admin_panel(client: AsyncClient, db: AsyncSession, gym: Gym) -> AsyncClient:
    await make_user(db, gym, Role.ADMIN, "admin.demo@example.com")
    assert await panel_login(client, "admin.demo@example.com") == 303
    return client


@pytest.fixture
async def coach_panel(client: AsyncClient, plan: Plan) -> AsyncClient:
    assert await panel_login(client, "entrenador.demo@example.com") == 303
    return client


async def test_admin_lands_on_the_overview(
    admin_panel: AsyncClient, members: dict[str, User]
) -> None:
    r = await admin_panel.get("/panel/")
    assert r.headers["location"] == "/panel/resumen"
    page = (await admin_panel.get("/panel/resumen")).text
    assert "Resumen del gimnasio" in page
    assert "Socios sin asistir" in page
    assert "lejos" in page and "15 días" in page
    assert "Enviar aviso" in page


async def test_admin_sends_a_notice_from_the_panel(
    admin_panel: AsyncClient, members: dict[str, User]
) -> None:
    socio = members["lejos"]
    r = await admin_panel.post(
        f"/panel/socios/{socio.id}/aviso", data={"csrf_token": admin_panel.cookies[CSRF_COOKIE]}
    )
    assert (r.status_code, r.headers["location"]) == (303, "/panel/resumen")
    page = (await admin_panel.get("/panel/resumen")).text
    assert "Aviso enviado" in page


async def test_admin_members_table_with_filters(
    admin_panel: AsyncClient, members: dict[str, User]
) -> None:
    page = (await admin_panel.get("/panel/admin/socios")).text
    assert "3 inscritos · 1 activos" in page
    for email in ("hoy@example.com", "lejos@example.com", "sinplan@example.com"):
        assert email in page
    away = (await admin_panel.get("/panel/admin/socios?estado=away")).text
    assert "lejos@example.com" in away and "hoy@example.com" not in away
    sin_plan = (await admin_panel.get("/panel/admin/socios?estado=noplan")).text
    assert "sinplan@example.com" in sin_plan and "lejos@example.com" not in sin_plan


async def test_trainers_cannot_see_admin_pages(
    coach_panel: AsyncClient, members: dict[str, User]
) -> None:
    assert (await coach_panel.get("/panel/resumen")).status_code == 403
    assert (await coach_panel.get("/panel/admin/socios")).status_code == 403
    r = await coach_panel.post(
        f"/panel/socios/{members['lejos'].id}/aviso",
        data={"csrf_token": coach_panel.cookies[CSRF_COOKIE]},
    )
    assert r.status_code == 403
    # Su página de inicio sigue siendo «Mis socios», sin enlaces de administración.
    assert (await coach_panel.get("/panel/")).headers["location"] == "/panel/socios"
    assert "/panel/resumen" not in (await coach_panel.get("/panel/socios")).text


async def test_my_members_shows_adherence_and_low_filter(
    coach_panel: AsyncClient, members: dict[str, User]
) -> None:
    page = (await coach_panel.get("/panel/socios")).text
    assert "Adherencia" in page and "Última sesión: hoy" in page
    low = (await coach_panel.get("/panel/socios?filtro=low")).text
    assert "hoy@example.com" in low  # 1 sesión de 3 previstas por semana: adherencia baja
    assert "sinplan@example.com" not in low
