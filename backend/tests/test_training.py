"""Ejercicios, planes y asignación: servicios y API JSON."""

import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Gym, Plan, PlanAssignment, Role, User
from app.services import training
from tests.conftest import login, make_user

PRESS = {"nombre": "Press de banca", "grupo_muscular": "Pecho", "equipo": "Barra"}


@pytest.fixture
async def trainer(db: AsyncSession, gym: Gym) -> User:
    return await make_user(db, gym, Role.ENTRENADOR, "entrenador.demo@example.com")


@pytest.fixture
async def member(db: AsyncSession, gym: Gym) -> User:
    return await make_user(db, gym, Role.SOCIO, "socio.demo@example.com")


@pytest.fixture
async def staff(client: AsyncClient, trainer: User) -> dict[str, str]:
    return await login(client, trainer.email)


async def new_plan(client: AsyncClient, headers: dict[str, str], nombre: str = "Fuerza 5×5") -> str:
    r = await client.post(
        "/api/v1/plans", json={"nombre": nombre, "sesiones_por_semana": 3}, headers=headers
    )
    assert r.status_code == 201, r.text
    return str(r.json()["id"])


async def new_exercise(client: AsyncClient, headers: dict[str, str], **over: str) -> str:
    r = await client.post("/api/v1/exercises", json={**PRESS, **over}, headers=headers)
    assert r.status_code == 201, r.text
    return str(r.json()["id"])


# --- Ejercicios -----------------------------------------------------------------


async def test_exercise_crud_and_group_filter(client: AsyncClient, staff: dict[str, str]) -> None:
    press = await new_exercise(client, staff)
    await new_exercise(client, staff, nombre="Sentadilla", grupo_muscular="Piernas")

    todos = (await client.get("/api/v1/exercises", headers=staff)).json()
    assert [e["nombre"] for e in todos] == ["Press de banca", "Sentadilla"]

    piernas = (await client.get("/api/v1/exercises?group=Piernas", headers=staff)).json()
    assert [e["nombre"] for e in piernas] == ["Sentadilla"]

    r = await client.put(
        f"/api/v1/exercises/{press}", json={**PRESS, "equipo": "Mancuernas"}, headers=staff
    )
    assert r.json()["equipo"] == "Mancuernas"

    assert (await client.delete(f"/api/v1/exercises/{press}", headers=staff)).status_code == 204
    assert len((await client.get("/api/v1/exercises", headers=staff)).json()) == 1


async def test_exercise_rejects_duplicate_name_and_unknown_group(
    client: AsyncClient, staff: dict[str, str]
) -> None:
    await new_exercise(client, staff)
    r = await client.post("/api/v1/exercises", json=PRESS, headers=staff)
    assert r.status_code == 409
    r = await client.post(
        "/api/v1/exercises",
        json={**PRESS, "nombre": "Otro", "grupo_muscular": "Dedos"},
        headers=staff,
    )
    assert r.status_code == 422


async def test_members_cannot_manage_exercises(client: AsyncClient, member: User) -> None:
    headers = await login(client, member.email)
    assert (await client.get("/api/v1/exercises", headers=headers)).status_code == 403
    assert (await client.post("/api/v1/exercises", json=PRESS, headers=headers)).status_code == 403


# --- Planes ---------------------------------------------------------------------


async def test_plan_with_exercises(client: AsyncClient, staff: dict[str, str]) -> None:
    press = await new_exercise(client, staff)
    plancha = await new_exercise(client, staff, nombre="Plancha", grupo_muscular="Core")
    plan = await new_plan(client, staff)

    r = await client.post(
        f"/api/v1/plans/{plan}/exercises",
        json={"exercise_id": press, "series": 5, "reps": "5", "peso_objetivo_kg": 50},
        headers=staff,
    )
    assert r.status_code == 201, r.text
    r = await client.post(
        f"/api/v1/plans/{plan}/exercises",
        json={"exercise_id": plancha, "series": 3, "reps": "45 s"},
        headers=staff,
    )
    filas = r.json()["ejercicios"]
    assert [(f["orden"], f["nombre"], f["reps"]) for f in filas] == [
        (1, "Press de banca", "5"),
        (2, "Plancha", "45 s"),
    ]
    assert filas[1]["peso_objetivo_kg"] is None  # peso corporal

    # Cambiar una fila y quitar la primera: la que queda pasa a ser la número 1.
    fila = filas[1]["id"]
    r = await client.put(
        f"/api/v1/plans/{plan}/exercises/{fila}",
        json={"series": 4, "reps": "60 s", "peso_objetivo_kg": None},
        headers=staff,
    )
    assert r.json()["ejercicios"][1]["series"] == 4
    r = await client.delete(f"/api/v1/plans/{plan}/exercises/{filas[0]['id']}", headers=staff)
    assert [(f["orden"], f["nombre"]) for f in r.json()["ejercicios"]] == [(1, "Plancha")]

    lista = (await client.get("/api/v1/plans", headers=staff)).json()
    assert lista[0]["num_ejercicios"] == 1


async def test_exercise_in_use_cannot_be_deleted(
    client: AsyncClient, staff: dict[str, str]
) -> None:
    press = await new_exercise(client, staff)
    plan = await new_plan(client, staff)
    await client.post(
        f"/api/v1/plans/{plan}/exercises",
        json={"exercise_id": press, "series": 3, "reps": "10"},
        headers=staff,
    )
    r = await client.delete(f"/api/v1/exercises/{press}", headers=staff)
    assert r.status_code == 409


async def test_plan_update_and_delete(client: AsyncClient, staff: dict[str, str]) -> None:
    plan = await new_plan(client, staff)
    r = await client.put(
        f"/api/v1/plans/{plan}",
        json={"nombre": "Fuerza 3×5", "sesiones_por_semana": 4},
        headers=staff,
    )
    assert (r.json()["nombre"], r.json()["sesiones_por_semana"]) == ("Fuerza 3×5", 4)
    assert (await client.delete(f"/api/v1/plans/{plan}", headers=staff)).status_code == 204
    assert (await client.get(f"/api/v1/plans/{plan}", headers=staff)).status_code == 404


# --- Asignación y socios --------------------------------------------------------


async def test_assign_plan_and_member_filters(
    client: AsyncClient, db: AsyncSession, gym: Gym, staff: dict[str, str], member: User
) -> None:
    await make_user(db, gym, Role.SOCIO, "sinplan.demo@example.com")
    plan = await new_plan(client, staff)

    r = await client.post(
        f"/api/v1/plans/{plan}/assign", json={"socio_id": str(member.id)}, headers=staff
    )
    assert r.status_code == 204, r.text

    socios = (await client.get("/api/v1/members", headers=staff)).json()
    assert {s["email"]: (s["plan"] or {}).get("nombre") for s in socios} == {
        "socio.demo@example.com": "Fuerza 5×5",
        "sinplan.demo@example.com": None,
    }
    sin_plan = (await client.get("/api/v1/members?filter=noplan", headers=staff)).json()
    assert [s["email"] for s in sin_plan] == ["sinplan.demo@example.com"]

    detalle = (await client.get(f"/api/v1/members/{member.id}", headers=staff)).json()
    assert detalle["plan"]["nombre"] == "Fuerza 5×5"

    planes = (await client.get("/api/v1/plans", headers=staff)).json()
    assert [s["nombre"] for s in planes[0]["socios"]] == [member.nombre]


async def test_reassigning_replaces_the_current_plan(
    client: AsyncClient, db: AsyncSession, gym: Gym, staff: dict[str, str], member: User
) -> None:
    a = await new_plan(client, staff, "Plan A")
    b = await new_plan(client, staff, "Plan B")
    for plan in (a, b):
        await client.post(
            f"/api/v1/plans/{plan}/assign", json={"socio_id": str(member.id)}, headers=staff
        )

    row = await training.get_member(db, gym.id, member.id)
    assert row.plan is not None and row.plan.nombre == "Plan B"
    # El plan anterior queda en el historial, cerrado; solo uno está vigente.
    historial = await training.assignment_history(db, gym.id, member.id)
    assert [(h.plan_id == row.plan.id, h.hasta is None) for h in historial] == [
        (False, False),
        (True, True),
    ]


async def test_plan_with_members_cannot_be_deleted(
    client: AsyncClient, staff: dict[str, str], member: User
) -> None:
    plan = await new_plan(client, staff)
    await client.post(
        f"/api/v1/plans/{plan}/assign", json={"socio_id": str(member.id)}, headers=staff
    )
    assert (await client.delete(f"/api/v1/plans/{plan}", headers=staff)).status_code == 409


async def test_only_members_can_receive_a_plan(
    client: AsyncClient, staff: dict[str, str], trainer: User
) -> None:
    plan = await new_plan(client, staff)
    r = await client.post(
        f"/api/v1/plans/{plan}/assign", json={"socio_id": str(trainer.id)}, headers=staff
    )
    assert r.status_code == 404


# --- Un gimnasio no ve ni toca datos de otro ------------------------------------


async def test_gyms_are_isolated(
    client: AsyncClient, db: AsyncSession, staff: dict[str, str], member: User, other_gym: Gym
) -> None:
    press = await new_exercise(client, staff)
    plan = await new_plan(client, staff)

    await make_user(db, other_gym, Role.ENTRENADOR, "entrenador.titan@example.com")
    ajeno = await make_user(db, other_gym, Role.SOCIO, "socio.titan@example.com")
    titan = await login(client, "entrenador.titan@example.com")

    # Titan no ve nada de Demo...
    assert (await client.get("/api/v1/exercises", headers=titan)).json() == []
    assert (await client.get("/api/v1/plans", headers=titan)).json() == []
    assert [s["email"] for s in (await client.get("/api/v1/members", headers=titan)).json()] == [
        "socio.titan@example.com"
    ]
    # ...ni puede leer, cambiar o borrar por id.
    assert (await client.get(f"/api/v1/plans/{plan}", headers=titan)).status_code == 404
    assert (await client.get(f"/api/v1/members/{member.id}", headers=titan)).status_code == 404
    assert (await client.delete(f"/api/v1/exercises/{press}", headers=titan)).status_code == 404
    r = await client.put(
        f"/api/v1/plans/{plan}", json={"nombre": "Robado", "sesiones_por_semana": 1}, headers=titan
    )
    assert r.status_code == 404

    # Titan no puede meter un ejercicio de Demo en un plan suyo.
    plan_titan = await new_plan(client, titan, "Plan Titan")
    r = await client.post(
        f"/api/v1/plans/{plan_titan}/exercises",
        json={"exercise_id": press, "series": 3, "reps": "10"},
        headers=titan,
    )
    assert r.status_code == 404

    # Demo no puede asignar su plan a un socio de Titan, ni Titan usar el plan de Demo.
    r = await client.post(
        f"/api/v1/plans/{plan}/assign", json={"socio_id": str(ajeno.id)}, headers=staff
    )
    assert r.status_code == 404
    r = await client.post(
        f"/api/v1/plans/{plan}/assign", json={"socio_id": str(ajeno.id)}, headers=titan
    )
    assert r.status_code == 404

    # El mismo nombre de ejercicio puede existir en dos gimnasios.
    assert (await client.post("/api/v1/exercises", json=PRESS, headers=titan)).status_code == 201


# --- Hallazgos de la revisión de seguridad -------------------------------------


async def test_assignment_history_is_scoped_to_the_gym(
    db: AsyncSession, gym: Gym, other_gym: Gym, member: User
) -> None:
    with pytest.raises(training.NotFound):
        await training.assignment_history(db, other_gym.id, member.id)


async def test_database_rejects_two_current_plans_for_one_member(
    db: AsyncSession, gym: Gym, trainer: User, member: User
) -> None:
    a = await training.create_plan(
        db, gym.id, creado_por=trainer.id, nombre="A", sesiones_por_semana=3
    )
    b = await training.create_plan(
        db, gym.id, creado_por=trainer.id, nombre="B", sesiones_por_semana=3
    )
    hoy = training._today()
    db.add_all(
        [
            PlanAssignment(socio_id=member.id, plan_id=a.id, desde=hoy),
            PlanAssignment(socio_id=member.id, plan_id=b.id, desde=hoy),
        ]
    )
    with pytest.raises(IntegrityError):
        await db.commit()


async def test_deleting_a_used_plan_keeps_the_history(
    client: AsyncClient, db: AsyncSession, gym: Gym, staff: dict[str, str], member: User
) -> None:
    viejo = await new_plan(client, staff, "Plan viejo")
    nuevo = await new_plan(client, staff, "Plan nuevo")
    for plan in (viejo, nuevo):
        await client.post(
            f"/api/v1/plans/{plan}/assign", json={"socio_id": str(member.id)}, headers=staff
        )

    assert (await client.delete(f"/api/v1/plans/{viejo}", headers=staff)).status_code == 204

    # Desaparece de la lista y ya no se puede usar...
    assert [p["nombre"] for p in (await client.get("/api/v1/plans", headers=staff)).json()] == [
        "Plan nuevo"
    ]
    assert (await client.get(f"/api/v1/plans/{viejo}", headers=staff)).status_code == 404
    r = await client.post(
        f"/api/v1/plans/{viejo}/assign", json={"socio_id": str(member.id)}, headers=staff
    )
    assert r.status_code == 404
    # ...pero el historial del socio lo conserva.
    historial = await training.assignment_history(db, gym.id, member.id)
    assert len(historial) == 2
    # Su nombre queda libre para un plan nuevo.
    assert (
        await client.post(
            "/api/v1/plans", json={"nombre": "Plan viejo", "sesiones_por_semana": 2}, headers=staff
        )
    ).status_code == 201


async def test_unused_plan_is_really_deleted(
    client: AsyncClient, db: AsyncSession, staff: dict[str, str]
) -> None:
    plan = await new_plan(client, staff)
    await client.delete(f"/api/v1/plans/{plan}", headers=staff)
    assert await db.scalar(select(Plan).where(Plan.nombre == "Fuerza 5×5")) is None


async def test_exercise_delete_race_is_a_conflict_not_a_crash(
    client: AsyncClient,
    staff: dict[str, str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    press = await new_exercise(client, staff)
    plan = await new_plan(client, staff)
    await client.post(
        f"/api/v1/plans/{plan}/exercises",
        json={"exercise_id": press, "series": 3, "reps": "10"},
        headers=staff,
    )

    # Simula que el ejercicio entró en un plan justo después de comprobarlo.
    async def never_in_use(*_: object) -> bool:
        return False

    monkeypatch.setattr(training, "_exercise_in_use", never_in_use)
    r = await client.delete(f"/api/v1/exercises/{press}", headers=staff)
    assert r.status_code == 409


async def test_search_text_has_a_length_limit(client: AsyncClient, staff: dict[str, str]) -> None:
    largo = "a" * 101
    assert (await client.get(f"/api/v1/exercises?q={largo}", headers=staff)).status_code == 422
    assert (await client.get(f"/api/v1/members?q={largo}", headers=staff)).status_code == 422
    assert (await client.get(f"/api/v1/members?q={'a' * 100}", headers=staff)).status_code == 200
