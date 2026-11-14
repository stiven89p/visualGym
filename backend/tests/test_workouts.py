"""Entrenar sin conexión: plan del socio, sincronización idempotente y resumen de hoy."""

import uuid
from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest
from httpx import AsyncClient
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Exercise, Gym, Plan, Role, SetLog, User, WorkoutSession
from app.models.training import MuscleGroup
from app.services import training
from tests.conftest import login, make_user

T0 = datetime(2026, 11, 12, 18, 0, tzinfo=UTC)


@pytest.fixture
async def trainer(db: AsyncSession, gym: Gym) -> User:
    return await make_user(db, gym, Role.ENTRENADOR, "entrenador.demo@example.com")


@pytest.fixture
async def member(db: AsyncSession, gym: Gym) -> User:
    return await make_user(db, gym, Role.SOCIO, "socio.demo@example.com")


@pytest.fixture
async def socio(client: AsyncClient, member: User) -> dict[str, str]:
    return await login(client, member.email)


@pytest.fixture
async def press(db: AsyncSession, gym: Gym) -> Exercise:
    return await training.create_exercise(
        db, gym.id, nombre="Press de banca", grupo=MuscleGroup.PECHO, equipo="Barra"
    )


@pytest.fixture
async def plancha(db: AsyncSession, gym: Gym) -> Exercise:
    return await training.create_exercise(
        db, gym.id, nombre="Plancha", grupo=MuscleGroup.CORE, equipo="Peso corporal"
    )


@pytest.fixture
async def plan(
    db: AsyncSession, gym: Gym, trainer: User, member: User, press: Exercise, plancha: Exercise
) -> Plan:
    plan = await training.create_plan(
        db, gym.id, creado_por=trainer.id, nombre="Tren superior A", sesiones_por_semana=3
    )
    await training.add_plan_exercise(
        db, gym.id, plan.id, exercise_id=press.id, series=4, reps="10", peso_objetivo_kg=Decimal(40)
    )
    await training.add_plan_exercise(
        db, gym.id, plan.id, exercise_id=plancha.id, series=3, reps="45 s", peso_objetivo_kg=None
    )
    await training.assign_plan(db, gym.id, plan.id, member.id)
    return plan


def session_json(
    sid: uuid.UUID, plan_id: uuid.UUID | None, *, done: bool = True
) -> dict[str, object]:
    return {
        "id": str(sid),
        "plan_id": str(plan_id) if plan_id else None,
        "iniciada_en": T0.isoformat(),
        "terminada_en": (T0 + timedelta(minutes=45)).isoformat() if done else None,
    }


def set_json(
    set_id: uuid.UUID,
    sid: uuid.UUID,
    exercise_id: uuid.UUID,
    n: int,
    kg: float | None = 40,
    reps: int = 10,
) -> dict[str, object]:
    return {
        "id": str(set_id),
        "session_id": str(sid),
        "exercise_id": str(exercise_id),
        "n_serie": n,
        "peso_kg": kg,
        "reps": reps,
        "hecha_en": (T0 + timedelta(minutes=n)).isoformat(),
    }


async def count(db: AsyncSession, model: type) -> int:
    return int(await db.scalar(select(func.count()).select_from(model)) or 0)


# --- GET /me/plan -----------------------------------------------------------------


async def test_member_downloads_the_current_plan(
    client: AsyncClient, socio: dict[str, str], plan: Plan
) -> None:
    r = await client.get("/api/v1/me/plan", headers=socio)
    assert r.status_code == 200, r.text
    body = r.json()["plan"]
    assert (body["id"], body["nombre"], body["sesiones_por_semana"]) == (
        str(plan.id),
        "Tren superior A",
        3,
    )
    filas = [
        (e["orden"], e["nombre"], e["grupo_muscular"], e["equipo"], e["series"], e["reps"])
        for e in body["ejercicios"]
    ]
    assert filas == [
        (1, "Press de banca", "Pecho", "Barra", 4, "10"),
        (2, "Plancha", "Core", "Peso corporal", 3, "45 s"),
    ]
    assert body["ejercicios"][0]["peso_objetivo_kg"] == "40.00"
    assert body["ejercicios"][1]["peso_objetivo_kg"] is None
    assert body["ejercicios"][0]["ultima"] is None


async def test_member_without_plan_gets_null(client: AsyncClient, socio: dict[str, str]) -> None:
    r = await client.get("/api/v1/me/plan", headers=socio)
    assert r.json() == {"plan": None}


async def test_staff_cannot_use_member_endpoints(
    client: AsyncClient, trainer: User, plan: Plan
) -> None:
    staff = await login(client, trainer.email)
    assert (await client.get("/api/v1/me/plan", headers=staff)).status_code == 403
    assert (await client.get("/api/v1/me/today", headers=staff)).status_code == 403
    r = await client.post("/api/v1/sync", json={"sesiones": [], "series": []}, headers=staff)
    assert r.status_code == 403


# --- POST /sync ---------------------------------------------------------------------


async def test_sync_stores_a_workout(
    client: AsyncClient, db: AsyncSession, socio: dict[str, str], plan: Plan, press: Exercise
) -> None:
    sid = uuid.uuid4()
    sets = [uuid.uuid4() for _ in range(2)]
    body = {
        "sesiones": [session_json(sid, plan.id)],
        "series": [
            set_json(sets[0], sid, press.id, 1),
            set_json(sets[1], sid, press.id, 2, kg=42.5),
        ],
    }
    r = await client.post("/api/v1/sync", json=body, headers=socio)
    assert r.status_code == 200, r.text
    assert r.json() == {
        "sesiones": [str(sid)],
        "series": [str(s) for s in sets],
        "rechazadas": [],
    }
    session = await db.get(WorkoutSession, sid)
    assert session is not None and session.plan_id == plan.id
    pesos = sorted(s.peso_kg for s in await db.scalars(select(SetLog)))
    assert pesos == [Decimal("40.00"), Decimal("42.50")]


async def test_resending_the_same_batch_does_not_duplicate(
    client: AsyncClient, db: AsyncSession, socio: dict[str, str], plan: Plan, press: Exercise
) -> None:
    sid = uuid.uuid4()
    body = {
        "sesiones": [session_json(sid, plan.id)],
        "series": [set_json(uuid.uuid4(), sid, press.id, n) for n in (1, 2, 3)],
    }
    for _ in range(3):
        r = await client.post("/api/v1/sync", json=body, headers=socio)
        assert r.status_code == 200
        assert len(r.json()["series"]) == 3
    assert (await count(db, WorkoutSession), await count(db, SetLog)) == (1, 3)


async def test_sets_can_arrive_out_of_order_and_in_later_batches(
    client: AsyncClient, db: AsyncSession, socio: dict[str, str], plan: Plan, press: Exercise
) -> None:
    sid = uuid.uuid4()
    # Primer envío: la sesión empezada y la serie 3 (las 1 y 2 aún no se enviaron).
    first = {
        "sesiones": [session_json(sid, plan.id, done=False)],
        "series": [set_json(uuid.uuid4(), sid, press.id, 3)],
    }
    assert (await client.post("/api/v1/sync", json=first, headers=socio)).status_code == 200
    # Segundo envío: solo las series 2 y 1, sin la sesión; y luego la sesión terminada.
    later = {"sesiones": [], "series": [set_json(uuid.uuid4(), sid, press.id, n) for n in (2, 1)]}
    r = await client.post("/api/v1/sync", json=later, headers=socio)
    assert r.json()["rechazadas"] == []
    done = {"sesiones": [session_json(sid, plan.id)], "series": []}
    await client.post("/api/v1/sync", json=done, headers=socio)

    session = await db.get(WorkoutSession, sid)
    assert session is not None and session.terminada_en is not None
    numeros = sorted(s.n_serie for s in await db.scalars(select(SetLog)))
    assert numeros == [1, 2, 3]


async def test_a_finished_session_is_not_reopened_by_an_old_copy(
    client: AsyncClient, db: AsyncSession, socio: dict[str, str], plan: Plan
) -> None:
    sid = uuid.uuid4()
    await client.post(
        "/api/v1/sync", json={"sesiones": [session_json(sid, plan.id)], "series": []}, headers=socio
    )
    stale = {"sesiones": [session_json(sid, plan.id, done=False)], "series": []}
    await client.post("/api/v1/sync", json=stale, headers=socio)
    db.expire_all()
    session = await db.get(WorkoutSession, sid)
    assert session is not None and session.terminada_en is not None


async def test_bodyweight_and_unknown_plan(
    client: AsyncClient, db: AsyncSession, socio: dict[str, str], plancha: Exercise
) -> None:
    # Un plan que ya no existe (o de otro gimnasio) no hace perder el entrenamiento.
    sid = uuid.uuid4()
    body = {
        "sesiones": [session_json(sid, uuid.uuid4())],
        "series": [set_json(uuid.uuid4(), sid, plancha.id, 1, kg=None, reps=45)],
    }
    r = await client.post("/api/v1/sync", json=body, headers=socio)
    assert r.json()["rechazadas"] == []
    session = await db.get(WorkoutSession, sid)
    assert session is not None and session.plan_id is None
    serie = await db.scalar(select(SetLog))
    assert serie is not None and serie.peso_kg is None


async def test_sync_rejects_what_does_not_belong_to_the_member(
    client: AsyncClient,
    db: AsyncSession,
    gym: Gym,
    other_gym: Gym,
    socio: dict[str, str],
    plan: Plan,
    press: Exercise,
) -> None:
    # Una sesión de otro socio del mismo gimnasio.
    otro = await make_user(db, gym, Role.SOCIO, "otro.demo@example.com")
    otro_id = otro.id
    otro_headers = await login(client, otro.email)
    ajena = uuid.uuid4()
    serie_ajena = uuid.uuid4()
    await client.post(
        "/api/v1/sync",
        json={
            "sesiones": [session_json(ajena, None)],
            "series": [set_json(serie_ajena, ajena, press.id, 1)],
        },
        headers=otro_headers,
    )
    ejercicio_ajeno = await training.create_exercise(
        db, other_gym.id, nombre="Ajeno", grupo=MuscleGroup.CORE, equipo="Barra"
    )

    mia = uuid.uuid4()
    body = {
        "sesiones": [
            session_json(ajena, plan.id, done=False),  # mismo id que la del otro socio
            session_json(mia, plan.id),
        ],
        "series": [
            set_json(uuid.uuid4(), ajena, press.id, 2),  # en la sesión del otro
            set_json(serie_ajena, mia, press.id, 1),  # mismo id que una serie del otro
            set_json(uuid.uuid4(), mia, ejercicio_ajeno.id, 1),  # ejercicio de otro gimnasio
            set_json(uuid.uuid4(), uuid.uuid4(), press.id, 1),  # sesión que no existe
        ],
    }
    r = await client.post("/api/v1/sync", json=body, headers=socio)
    assert r.status_code == 200
    out = r.json()
    assert out["sesiones"] == [str(mia)]
    assert out["series"] == []
    assert len(out["rechazadas"]) == 5
    assert all(x["motivo"] for x in out["rechazadas"])

    # Lo del otro socio sigue intacto.
    db.expire_all()
    sesion_ajena = await db.get(WorkoutSession, ajena)
    assert sesion_ajena is not None and sesion_ajena.socio_id == otro_id
    assert sesion_ajena.terminada_en is not None
    serie = await db.get(SetLog, serie_ajena)
    assert serie is not None and serie.session_id == ajena


async def test_invalid_items_are_rejected_one_by_one(
    client: AsyncClient, db: AsyncSession, socio: dict[str, str], plan: Plan, press: Exercise
) -> None:
    buena, mala = uuid.uuid4(), uuid.uuid4()
    sin_zona = session_json(mala, plan.id) | {"iniciada_en": "2026-11-12T18:00:00"}
    serie_buena, serie_mala = uuid.uuid4(), uuid.uuid4()
    body = {
        "sesiones": [session_json(buena, plan.id), sin_zona],
        "series": [
            set_json(serie_buena, buena, press.id, 1),
            set_json(serie_mala, buena, press.id, 2, kg=1000),  # más de 999 kg
            {"id": "no-es-un-uuid", "reps": 3},  # sin id válido: no se puede ni rechazar
        ],
    }
    r = await client.post("/api/v1/sync", json=body, headers=socio)
    assert r.status_code == 200, r.text
    out = r.json()
    assert out["sesiones"] == [str(buena)]
    assert out["series"] == [str(serie_buena)]
    assert {x["id"] for x in out["rechazadas"]} == {str(mala), str(serie_mala)}
    assert all(x["motivo"].startswith("Datos no válidos") for x in out["rechazadas"])
    assert (await count(db, WorkoutSession), await count(db, SetLog)) == (1, 1)


async def test_batch_size_is_still_limited(
    client: AsyncClient, socio: dict[str, str], plan: Plan, press: Exercise
) -> None:
    sid = uuid.uuid4()
    demasiadas = [set_json(uuid.uuid4(), sid, press.id, 1) for _ in range(1001)]
    r = await client.post(
        "/api/v1/sync", json={"sesiones": [], "series": demasiadas}, headers=socio
    )
    assert r.status_code == 422


async def test_last_set_appears_in_the_plan(
    client: AsyncClient, socio: dict[str, str], plan: Plan, press: Exercise
) -> None:
    sid = uuid.uuid4()
    body = {
        "sesiones": [session_json(sid, plan.id)],
        "series": [
            set_json(uuid.uuid4(), sid, press.id, 1, kg=37.5),
            set_json(uuid.uuid4(), sid, press.id, 2, kg=40, reps=8),
        ],
    }
    await client.post("/api/v1/sync", json=body, headers=socio)
    ejercicios = (await client.get("/api/v1/me/plan", headers=socio)).json()["plan"]["ejercicios"]
    assert ejercicios[0]["ultima"] == {"peso_kg": "40.00", "reps": 8}
    assert ejercicios[1]["ultima"] is None


async def test_sets_of_a_deleted_exercise_are_still_accepted(
    client: AsyncClient,
    db: AsyncSession,
    gym: Gym,
    trainer: User,
    socio: dict[str, str],
    plan: Plan,
    press: Exercise,
) -> None:
    # El socio entrena sin conexión con "Press de banca"...
    sid = uuid.uuid4()
    body = {
        "sesiones": [session_json(sid, plan.id)],
        "series": [set_json(uuid.uuid4(), sid, press.id, 1)],
    }
    # ...mientras tanto el entrenador lo quita del plan y lo borra de la biblioteca.
    await training.remove_plan_exercise(db, gym.id, plan.id, plan.ejercicios[0].id)
    await training.delete_exercise(db, gym.id, press.id)
    assert press.id not in {e.id for e in await training.list_exercises(db, gym.id)}

    # Al volver la señal, la serie se guarda igual.
    r = await client.post("/api/v1/sync", json=body, headers=socio)
    assert r.json()["rechazadas"] == []
    assert await count(db, SetLog) == 1

    # Y el nombre queda libre para un ejercicio nuevo.
    nuevo = await training.create_exercise(
        db, gym.id, nombre="Press de banca", grupo=MuscleGroup.PECHO, equipo="Mancuernas"
    )
    assert nuevo.id != press.id


async def test_deleted_exercise_cannot_be_added_to_a_plan(
    db: AsyncSession, gym: Gym, plan: Plan, plancha: Exercise
) -> None:
    await training.remove_plan_exercise(db, gym.id, plan.id, plan.ejercicios[1].id)
    await training.delete_exercise(db, gym.id, plancha.id)
    with pytest.raises(training.NotFound):
        await training.add_plan_exercise(
            db, gym.id, plan.id, exercise_id=plancha.id, series=3, reps="10", peso_objetivo_kg=None
        )


# --- GET /me/today ------------------------------------------------------------------


async def test_today_summarises_the_week(
    client: AsyncClient, socio: dict[str, str], plan: Plan
) -> None:
    ahora = datetime.now(UTC)
    lunes = (ahora - timedelta(days=ahora.weekday())).replace(
        hour=12, minute=0, second=0, microsecond=0
    )
    hace_dos_semanas = lunes - timedelta(days=14)
    sesiones = [
        session_json(uuid.uuid4(), plan.id) | {"iniciada_en": lunes.isoformat()},
        session_json(uuid.uuid4(), plan.id) | {"iniciada_en": hace_dos_semanas.isoformat()},
    ]
    await client.post("/api/v1/sync", json={"sesiones": sesiones, "series": []}, headers=socio)

    r = await client.get("/api/v1/me/today?tz=UTC", headers=socio)
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["plan"] == {
        "id": str(plan.id),
        "nombre": "Tren superior A",
        "sesiones_por_semana": 3,
        "num_ejercicios": 2,
    }
    assert body["semana"]["inicio"] == lunes.date().isoformat()
    assert body["semana"]["dias_con_sesion"] == [lunes.date().isoformat()]
    assert (body["semana"]["hechas"], body["semana"]["objetivo"]) == (1, 3)
    assert body["ultima_sesion"].startswith(lunes.date().isoformat())


async def test_today_rejects_an_unknown_time_zone(
    client: AsyncClient, socio: dict[str, str]
) -> None:
    r = await client.get("/api/v1/me/today?tz=Marte/Olympus", headers=socio)
    assert r.status_code == 422
