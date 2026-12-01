"""Panel: reporte por socio, acciones del admin y filtro de inactivos."""

# Las fixtures se importan de test_panel_stats; pytest las inyecta por nombre.
# ruff: noqa: F811

from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Gym, Plan, Role, User
from app.services import training
from app.web.session import CSRF_COOKIE
from tests.conftest import PASSWORD, make_user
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


# --- Acciones del admin ------------------------------------------------------------


async def test_admin_deactivates_and_member_cannot_log_in(
    admin_panel: AsyncClient, members: dict[str, User]
) -> None:
    socio = members["hoy"]
    url = f"/panel/socios/{socio.id}/estado"
    assert await post(admin_panel, url, activo="0") == f"/panel/socios/{socio.id}"
    r = await admin_panel.post(
        "/api/v1/auth/login", json={"email": socio.email, "password": PASSWORD}
    )
    assert r.status_code == 401
    await post(admin_panel, url, activo="1")
    r = await admin_panel.post(
        "/api/v1/auth/login", json={"email": socio.email, "password": PASSWORD}
    )
    assert r.status_code == 200


async def test_trainer_cannot_change_status_or_coach(
    coach_panel: AsyncClient, members: dict[str, User]
) -> None:
    socio = members["hoy"]
    token = coach_panel.cookies[CSRF_COOKIE]
    r = await coach_panel.post(
        f"/panel/socios/{socio.id}/estado", data={"activo": "0", "csrf_token": token}
    )
    assert r.status_code == 403
    r = await coach_panel.post(
        f"/panel/socios/{socio.id}/entrenador", data={"entrenador_id": "", "csrf_token": token}
    )
    assert r.status_code == 403


async def test_admin_assigns_coach(
    admin_panel: AsyncClient, db: AsyncSession, gym: Gym, members: dict[str, User]
) -> None:
    coach = await make_user(db, gym, Role.ENTRENADOR, "carlos@example.com")
    socio = members["hoy"]
    location = await post(
        admin_panel, f"/panel/socios/{socio.id}/entrenador", entrenador_id=str(coach.id)
    )
    assert location == f"/panel/socios/{socio.id}"
    assert f"Entrenador: {coach.nombre}" in (await admin_panel.get(location)).text
    assert coach.nombre in (await admin_panel.get("/panel/admin/socios")).text


async def test_assign_coach_from_other_gym_is_404(
    admin_panel: AsyncClient, db: AsyncSession, other_gym: Gym, members: dict[str, User]
) -> None:
    foreign = await make_user(db, other_gym, Role.ENTRENADOR, "coach@titan.com")
    r = await admin_panel.post(
        f"/panel/socios/{members['hoy'].id}/entrenador",
        data={"entrenador_id": str(foreign.id), "csrf_token": admin_panel.cookies[CSRF_COOKIE]},
    )
    assert r.status_code == 404


async def test_inactive_filter_lists_only_inactive(
    admin_panel: AsyncClient, db: AsyncSession, gym: Gym, members: dict[str, User]
) -> None:
    await training.set_member_active(db, gym.id, members["lejos"].id, False)
    page = (await admin_panel.get("/panel/admin/socios?estado=inactive")).text
    assert f'href="/panel/socios/{members["lejos"].id}"' in page
    assert f'href="/panel/socios/{members["hoy"].id}"' not in page
    assert "Inactivos <span>1</span>" in page


async def test_status_forms_need_csrf(admin_panel: AsyncClient, members: dict[str, User]) -> None:
    r = await admin_panel.post(
        f"/panel/socios/{members['hoy'].id}/estado", data={"activo": "0", "csrf_token": "x"}
    )
    assert r.status_code == 403


async def test_inactive_row_shows_inactive_state(
    admin_panel: AsyncClient, db: AsyncSession, gym: Gym, members: dict[str, User]
) -> None:
    await training.set_member_active(db, gym.id, members["lejos"].id, False)
    page = (await admin_panel.get("/panel/admin/socios?estado=inactive")).text
    assert "state-inactive" in page
    assert "Enviar aviso" not in page
