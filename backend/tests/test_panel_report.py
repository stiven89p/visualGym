"""Panel: reporte por socio, acciones del admin y filtro de inactivos."""

# Las fixtures se importan de test_panel_stats; pytest las inyecta por nombre.
# ruff: noqa: F811

from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Gym, Plan, Role, User
from app.services import training
from tests.conftest import make_user
from tests.test_panel_stats import (  # noqa: F401 (fixtures)
    admin_panel,
    coach_panel,
    members,
    plan,
)
from tests.test_panel_training import post


async def test_report_shows_member_charts_and_sessions(
    admin_panel: AsyncClient, members: dict[str, User]
) -> None:
    r = await admin_panel.get(f"/panel/socios/{members['hoy'].id}")
    assert r.status_code == 200
    assert members["hoy"].nombre in r.text
    assert 'role="img"' in r.text
    assert "Asistencia" in r.text
    assert "Últimas sesiones" in r.text
    assert "Desactivar" in r.text


async def test_trainer_sees_report_without_admin_controls(
    coach_panel: AsyncClient, members: dict[str, User]
) -> None:
    r = await coach_panel.get(f"/panel/socios/{members['hoy'].id}")
    assert r.status_code == 200
    assert "Desactivar" not in r.text
    assert 'name="entrenador_id"' not in r.text


async def test_report_of_other_gym_is_404(
    admin_panel: AsyncClient, db: AsyncSession, other_gym: Gym
) -> None:
    foreign = await make_user(db, other_gym, Role.SOCIO, "socio@titan.com")
    r = await admin_panel.get(f"/panel/socios/{foreign.id}")
    assert r.status_code == 404


async def test_trainer_cannot_open_inactive_member(
    coach_panel: AsyncClient, db: AsyncSession, gym: Gym, members: dict[str, User]
) -> None:
    await training.set_member_active(db, gym.id, members["hoy"].id, False)
    assert (await coach_panel.get(f"/panel/socios/{members['hoy'].id}")).status_code == 404


async def test_admin_opens_inactive_member(
    admin_panel: AsyncClient, db: AsyncSession, gym: Gym, members: dict[str, User]
) -> None:
    await training.set_member_active(db, gym.id, members["hoy"].id, False)
    r = await admin_panel.get(f"/panel/socios/{members['hoy'].id}")
    assert r.status_code == 200
    assert "Inactivo" in r.text
    assert "Reactivar" in r.text


async def test_report_for_member_without_data(
    admin_panel: AsyncClient, db: AsyncSession, gym: Gym
) -> None:
    nuevo = await make_user(db, gym, Role.SOCIO, "nuevo@example.com")
    r = await admin_panel.get(f"/panel/socios/{nuevo.id}")
    assert r.status_code == 200
    assert "Sin datos" in r.text


async def test_plan_form_returns_to_report(
    coach_panel: AsyncClient, plan: Plan, members: dict[str, User]
) -> None:
    socio = members["sinplan"]
    url = f"/panel/socios/{socio.id}/plan"
    assert await post(coach_panel, url, plan_id=str(plan.id), volver="reporte") == (
        f"/panel/socios/{socio.id}"
    )
    assert await post(coach_panel, url, plan_id=str(plan.id)) == f"/panel/socios?sel={socio.id}"


async def test_lists_link_to_report(admin_panel: AsyncClient, members: dict[str, User]) -> None:
    link = f'href="/panel/socios/{members["hoy"].id}"'
    assert link in (await admin_panel.get("/panel/socios")).text
    assert link in (await admin_panel.get("/panel/admin/socios")).text
