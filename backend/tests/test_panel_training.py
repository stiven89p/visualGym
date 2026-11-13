"""Pantallas del panel: Mis socios, Planes y Ejercicios."""

import re
import uuid

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Gym, Role, User
from app.services import training
from app.web.session import CSRF_COOKIE
from tests.conftest import make_user
from tests.test_panel import panel_login


@pytest.fixture
async def member(db: AsyncSession, gym: Gym) -> User:
    return await make_user(db, gym, Role.SOCIO, "socio.demo@example.com")


@pytest.fixture
async def panel(client: AsyncClient, db: AsyncSession, gym: Gym) -> AsyncClient:
    """Cliente con la sesión de un entrenador de Gimnasio Demo."""
    await make_user(db, gym, Role.ENTRENADOR, "entrenador.demo@example.com")
    assert await panel_login(client, "entrenador.demo@example.com") == 303
    return client


async def post(client: AsyncClient, url: str, **data: str | list[str]) -> str:
    """Envía un formulario del panel y devuelve a dónde redirige."""
    r = await client.post(url, data={**data, "csrf_token": client.cookies[CSRF_COOKIE]})
    assert r.status_code == 303, r.text
    return r.headers["location"]


async def test_home_goes_to_members(panel: AsyncClient) -> None:
    r = await panel.get("/panel/")
    assert (r.status_code, r.headers["location"]) == (303, "/panel/socios")


@pytest.mark.parametrize("path", ["/panel/socios", "/panel/planes", "/panel/ejercicios"])
async def test_pages_need_a_session(client: AsyncClient, gym: Gym, path: str) -> None:
    r = await client.get(path)
    assert (r.status_code, r.headers["location"]) == (303, "/panel/login")


async def test_trainer_builds_a_plan_and_assigns_it(
    panel: AsyncClient, db: AsyncSession, gym: Gym, member: User
) -> None:
    gym_id, member_id = gym.id, member.id

    # 1. Crea dos ejercicios en la biblioteca.
    await post(panel, "/panel/ejercicios", nombre="Sentadilla", grupo="Piernas", equipo="Barra")
    await post(panel, "/panel/ejercicios", nombre="Plancha", grupo="Core", equipo="Peso corporal")
    page = (await panel.get("/panel/ejercicios?grupo=Core")).text
    assert "Plancha" in page and "Sentadilla" not in page
    assert "1 ejercicio" in page

    # 2. Crea un plan; el panel lo deja seleccionado.
    location = await post(panel, "/panel/planes", nombre="Piernas y core", sesiones="3")
    match = re.fullmatch(r"/panel/planes\?sel=([0-9a-f-]+)", location)
    assert match is not None
    plan_id = match.group(1)

    # 3. Le agrega los ejercicios seleccionados en la biblioteca.
    ids = [str(e.id) for e in await training.list_exercises(db, gym_id)]
    assert await post(panel, "/panel/ejercicios/agregar", plan_id=plan_id, exercise_ids=ids) == (
        f"/panel/planes?sel={plan_id}"
    )
    page = (await panel.get(location)).text
    assert "Piernas y core" in page and "Sentadilla" in page and "Plancha" in page

    # 4. Ajusta una fila y quita la otra.
    plan = await training.get_plan(db, gym_id, uuid.UUID(plan_id))
    plancha, sentadilla = plan.ejercicios
    await post(
        panel,
        f"/panel/planes/{plan_id}/ejercicios/{sentadilla.id}",
        series="5",
        reps="5",
        peso="62,5",
    )
    await post(panel, f"/panel/planes/{plan_id}/ejercicios/{plancha.id}/quitar")
    db.expire_all()
    plan = await training.get_plan(db, gym_id, uuid.UUID(plan_id))
    filas = [
        (r.orden, r.exercise.nombre, r.series, str(r.peso_objetivo_kg)) for r in plan.ejercicios
    ]
    assert filas == [(1, "Sentadilla", 5, "62.50")]

    # 5. Se lo asigna al socio y aparece en "Mis socios".
    await post(panel, f"/panel/socios/{member_id}/plan", plan_id=plan_id)
    page = (await panel.get(f"/panel/socios?sel={member_id}")).text
    assert "Piernas y core" in page and "62,5 kg" in page

    sin_plan = (await panel.get("/panel/socios?filtro=noplan")).text
    assert "Ningún socio" in sin_plan

    # 6. Y se le puede quitar.
    await post(panel, f"/panel/socios/{member_id}/plan", plan_id="")
    assert (await training.get_member(db, gym_id, member_id)).plan is None


async def test_invalid_form_shows_a_message(panel: AsyncClient) -> None:
    location = await post(panel, "/panel/planes", nombre="  ", sesiones="9")
    page = (await panel.get(location)).text
    assert "Revisa los datos" in page
    # El mensaje se muestra una sola vez.
    assert "Revisa los datos" not in (await panel.get("/panel/planes")).text


async def test_duplicate_name_shows_the_reason(panel: AsyncClient) -> None:
    await post(panel, "/panel/planes", nombre="Fuerza", sesiones="3")
    location = await post(panel, "/panel/planes", nombre="Fuerza", sesiones="3")
    assert "Ya hay un plan con ese nombre" in (await panel.get(location)).text


async def test_forms_need_the_csrf_token(panel: AsyncClient) -> None:
    r = await panel.post(
        "/panel/planes", data={"nombre": "Fuerza", "sesiones": "3", "csrf_token": "falso"}
    )
    assert r.status_code == 403
    assert "Fuerza" not in (await panel.get("/panel/planes")).text


async def test_panel_cannot_touch_another_gym(
    panel: AsyncClient, db: AsyncSession, other_gym: Gym
) -> None:
    ajeno = await make_user(db, other_gym, Role.SOCIO, "socio.titan@example.com")
    plan_ajeno = await training.create_plan(
        db, other_gym.id, creado_por=ajeno.id, nombre="Plan Titan", sesiones_por_semana=3
    )
    await post(panel, "/panel/planes", nombre="Plan Demo", sesiones="3")

    assert "Plan Titan" not in (await panel.get("/panel/planes")).text
    assert "socio.titan" not in (await panel.get("/panel/socios")).text

    csrf = {"csrf_token": panel.cookies[CSRF_COOKIE]}
    r = await panel.post(f"/panel/planes/{plan_ajeno.id}/borrar", data=csrf)
    assert r.status_code == 404
    r = await panel.post(
        f"/panel/socios/{ajeno.id}/plan", data={**csrf, "plan_id": str(plan_ajeno.id)}
    )
    assert r.status_code == 404
    assert (await training.get_plan(db, other_gym.id, plan_ajeno.id)).nombre == "Plan Titan"


async def test_add_to_plan_is_all_or_nothing(
    panel: AsyncClient, db: AsyncSession, gym: Gym, other_gym: Gym
) -> None:
    gym_id = gym.id
    await post(panel, "/panel/ejercicios", nombre="Sentadilla", grupo="Piernas", equipo="Barra")
    location = await post(panel, "/panel/planes", nombre="Piernas", sesiones="3")
    plan_id = location.rsplit("=", 1)[1]
    propio = str((await training.list_exercises(db, gym_id))[0].id)
    ajeno = await training.create_exercise(
        db, other_gym.id, nombre="Ajeno", grupo=training.MuscleGroup.CORE, equipo="Barra"
    )

    # Un id de otro gimnasio: no se guarda nada, ni siquiera el ejercicio propio.
    csrf = panel.cookies[CSRF_COOKIE]
    r = await panel.post(
        "/panel/ejercicios/agregar",
        data={"csrf_token": csrf, "plan_id": plan_id, "exercise_ids": [propio, str(ajeno.id)]},
    )
    assert r.status_code == 404
    db.expire_all()
    assert (await training.get_plan(db, gym_id, uuid.UUID(plan_id))).ejercicios == []

    # Repetidos: se agrega una sola vez.
    await post(panel, "/panel/ejercicios/agregar", plan_id=plan_id, exercise_ids=[propio, propio])
    db.expire_all()
    assert len((await training.get_plan(db, gym_id, uuid.UUID(plan_id))).ejercicios) == 1


async def test_add_to_plan_rejects_huge_lists(panel: AsyncClient, gym: Gym) -> None:
    location = await post(panel, "/panel/planes", nombre="Piernas", sesiones="3")
    plan_id = location.rsplit("=", 1)[1]
    ids = [str(uuid.uuid4()) for _ in range(51)]
    location = await post(panel, "/panel/ejercicios/agregar", plan_id=plan_id, exercise_ids=ids)
    assert "Puedes agregar hasta 50" in (await panel.get(location)).text


async def test_panel_ignores_unknown_filter_and_long_search(panel: AsyncClient) -> None:
    r = await panel.get('/panel/socios?filtro="><b>x</b>&q=' + "a" * 500)
    assert r.status_code == 200
    assert "<b>x</b>" not in r.text and "&lt;b&gt;" not in r.text
    assert "a" * 101 not in r.text
