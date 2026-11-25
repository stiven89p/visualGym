"""Progreso y estadísticas: adherencia, estado del socio, resumen del gimnasio y avisos."""

import uuid
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Exercise, Gym, Plan, Role, SetLog, User, WorkoutSession
from app.models.training import MuscleGroup
from app.services import stats, training
from tests.conftest import login, make_user

TZ = ZoneInfo("America/Bogota")
# Jueves 12 de noviembre de 2026, 18:00 en Bogotá.
NOW = datetime(2026, 11, 12, 23, 0, tzinfo=UTC)


@pytest.fixture
async def trainer(db: AsyncSession, gym: Gym) -> User:
    return await make_user(db, gym, Role.ENTRENADOR, "entrenador.demo@example.com")


@pytest.fixture
async def admin(db: AsyncSession, gym: Gym) -> User:
    return await make_user(db, gym, Role.ADMIN, "admin.demo@example.com")


@pytest.fixture
async def press(db: AsyncSession, gym: Gym) -> Exercise:
    return await training.create_exercise(
        db, gym.id, nombre="Press de banca", grupo=MuscleGroup.PECHO, equipo="Barra"
    )


@pytest.fixture
async def plan(db: AsyncSession, gym: Gym, trainer: User, press: Exercise) -> Plan:
    plan = await training.create_plan(
        db, gym.id, creado_por=trainer.id, nombre="Fuerza", sesiones_por_semana=3
    )
    await training.add_plan_exercise(
        db, gym.id, plan.id, exercise_id=press.id, series=3, reps="5", peso_objetivo_kg=Decimal(40)
    )
    return plan


async def member(db: AsyncSession, gym: Gym, email: str, *, registered_days_ago: int = 60) -> User:
    user = await make_user(db, gym, Role.SOCIO, email)
    user.creado_en = NOW - timedelta(days=registered_days_ago)
    await db.commit()
    return user


async def assign(db: AsyncSession, gym: Gym, plan: Plan, user: User, days_ago: int = 60) -> None:
    await training.assign_plan(db, gym.id, plan.id, user.id)
    current = (await training.assignment_history(db, gym.id, user.id))[-1]
    current.desde = (NOW - timedelta(days=days_ago)).date()
    await db.commit()


async def train(
    db: AsyncSession,
    user: User,
    days_ago: float,
    *,
    plan: Plan | None = None,
    sets: list[tuple[Exercise, float | None, int]] = (),  # type: ignore[assignment]
) -> None:
    start = NOW - timedelta(days=days_ago)
    session = WorkoutSession(
        id=uuid.uuid4(),
        socio_id=user.id,
        plan_id=plan.id if plan else None,
        iniciada_en=start,
        terminada_en=start + timedelta(minutes=45),
    )
    db.add(session)
    await db.flush()  # la sesión antes que sus series (clave foránea)
    for n, (exercise, kg, reps) in enumerate(sets, start=1):
        db.add(
            SetLog(
                id=uuid.uuid4(),
                session_id=session.id,
                exercise_id=exercise.id,
                n_serie=n,
                peso_kg=Decimal(str(kg)) if kg is not None else None,
                reps=reps,
                hecha_en=start + timedelta(minutes=n),
            )
        )
    await db.commit()


# --- Adherencia y estado ------------------------------------------------------------


async def test_adherence_counts_training_days_against_the_plan(
    db: AsyncSession, gym: Gym, plan: Plan
) -> None:
    laura = await member(db, gym, "laura@example.com")
    await assign(db, gym, plan, laura)
    # 9 días distintos en 4 semanas, con 2 sesiones el mismo día (cuenta una vez).
    for d in [1, 3, 5, 8, 10, 12, 15, 17, 20, 20.1]:
        await train(db, laura, d, plan=plan)
    # Una sesión de hace más de 4 semanas no cuenta.
    await train(db, laura, 40, plan=plan)

    row = (await stats.member_stats(db, gym.id, now=NOW, tz=TZ))[0]
    assert row.adherence == 75  # 9 de 12 (3 por semana × 4 semanas)
    assert row.status == "active"
    assert row.days_away == 1


async def test_adherence_is_prorated_for_a_new_plan_and_capped(
    db: AsyncSession, gym: Gym, plan: Plan
) -> None:
    ana = await member(db, gym, "ana@example.com")
    await assign(db, gym, plan, ana, days_ago=14)  # 2 semanas: 6 sesiones previstas
    for d in [1, 2, 3, 4, 5, 6, 7, 8]:  # 8 hechas: más de lo previsto
        await train(db, ana, d, plan=plan)
    row = (await stats.member_stats(db, gym.id, now=NOW, tz=TZ))[0]
    assert row.adherence == 100


async def test_status_of_each_member(db: AsyncSession, gym: Gym, plan: Plan) -> None:
    activo = await member(db, gym, "activo@example.com")
    lejos = await member(db, gym, "lejos@example.com")
    nuevo = await member(db, gym, "nuevo@example.com", registered_days_ago=3)
    nunca = await member(db, gym, "nunca@example.com", registered_days_ago=30)
    sin_plan = await member(db, gym, "sinplan@example.com")
    for u in (activo, lejos, nuevo, nunca):
        await assign(db, gym, plan, u)
    await train(db, activo, 2, plan=plan)
    await train(db, lejos, 14, plan=plan)
    await train(db, sin_plan, 1)

    rows = {r.user.email: r for r in await stats.member_stats(db, gym.id, now=NOW, tz=TZ)}
    assert {e: r.status for e, r in rows.items()} == {
        "activo@example.com": "active",
        "lejos@example.com": "away",
        "nuevo@example.com": "active",  # se acaba de inscribir
        "nunca@example.com": "away",  # inscrito hace un mes y nunca vino
        "sinplan@example.com": "noplan",
    }
    assert rows["lejos@example.com"].days_away == 14
    assert rows["nunca@example.com"].last_session is None
    assert rows["sinplan@example.com"].adherence is None


# --- Resumen del gimnasio -------------------------------------------------------------


async def test_overview_of_the_gym(db: AsyncSession, gym: Gym, other_gym: Gym, plan: Plan) -> None:
    a = await member(db, gym, "a@example.com")
    b = await member(db, gym, "b@example.com")
    c = await member(db, gym, "c@example.com")
    for u in (a, b, c):
        await assign(db, gym, plan, u)
    await train(db, a, 0.1, plan=plan)  # hoy
    await train(db, a, 0.2, plan=plan)  # hoy otra vez: un socio cuenta una vez
    await train(db, b, 0.3, plan=plan)  # hoy
    await train(db, b, 1, plan=plan)  # ayer
    await train(db, c, 20, plan=plan)  # sin asistir
    ajeno = await member(db, other_gym, "ajeno@example.com")
    await train(db, ajeno, 0.1)  # otro gimnasio: no cuenta

    o = await stats.overview(db, gym.id, now=NOW, tz=TZ)
    assert (o.members, o.active, o.today) == (3, 2, 2)
    assert [d.day for d in o.days] == [date(2026, 11, 6) + timedelta(days=i) for i in range(7)]
    assert [d.members for d in o.days][-2:] == [1, 2]
    assert [r.user.email for r in o.away] == ["c@example.com"]
    assert o.adherence is not None


# --- Avisos ---------------------------------------------------------------------------


async def test_admin_sends_a_notice_to_an_inactive_member(
    client: AsyncClient,
    db: AsyncSession,
    gym: Gym,
    other_gym: Gym,
    admin: User,
    trainer: User,
) -> None:
    lejos = await member(db, gym, "lejos@example.com")
    ajeno = await make_user(db, other_gym, Role.SOCIO, "ajeno@example.com")
    headers = await login(client, admin.email)

    r = await client.post(f"/api/v1/members/{lejos.id}/notice", headers=headers)
    assert r.status_code == 201, r.text
    assert r.json()["tipo"] == "inactividad"
    assert lejos.id in await stats.recently_noticed(db, gym.id, now=datetime.now(UTC))

    # Solo administradores, y solo a socios de su gimnasio.
    staff = await login(client, trainer.email)
    assert (
        await client.post(f"/api/v1/members/{lejos.id}/notice", headers=staff)
    ).status_code == 403
    r = await client.post(f"/api/v1/members/{ajeno.id}/notice", headers=headers)
    assert r.status_code == 404


# --- API: estadísticas para el panel y progreso del socio ----------------------------


async def test_members_endpoint_includes_adherence_and_filters(
    client: AsyncClient, db: AsyncSession, gym: Gym, plan: Plan, trainer: User
) -> None:
    laura = await member(db, gym, "laura@example.com")
    await assign(db, gym, plan, laura)
    # La API cuenta desde la hora real, no desde NOW: la sesión es de ayer de verdad.
    await train(db, laura, 1 - (datetime.now(UTC) - NOW) / timedelta(days=1), plan=plan)
    headers = await login(client, trainer.email)
    socios = (await client.get("/api/v1/members", headers=headers)).json()
    assert socios[0]["estado"] == "active"
    assert socios[0]["adherencia"] is not None
    assert socios[0]["ultima_sesion"] is not None
    low = (await client.get("/api/v1/members?filter=low", headers=headers)).json()
    assert [s["email"] for s in low] == ["laura@example.com"]  # 1 de 12: adherencia baja
    away = (await client.get("/api/v1/members?filter=away", headers=headers)).json()
    assert away == []


async def test_overview_endpoint_is_for_admins(
    client: AsyncClient, admin: User, trainer: User
) -> None:
    r = await client.get("/api/v1/stats/overview", headers=await login(client, admin.email))
    assert r.status_code == 200, r.text
    assert set(r.json()) >= {"socios", "activos", "hoy", "adherencia", "dias", "sin_asistir"}
    r = await client.get("/api/v1/stats/overview", headers=await login(client, trainer.email))
    assert r.status_code == 403


async def test_member_progress(
    client: AsyncClient, db: AsyncSession, gym: Gym, plan: Plan, press: Exercise
) -> None:
    yo = await member(db, gym, "yo@example.com")
    await assign(db, gym, plan, yo)
    hoy = datetime.now(UTC)
    # Mejor marca semanal: 35 hace tres semanas, 37,5 hace una, 40 esta semana.
    for days_ago, kgs in [(21, [30, 35]), (7, [37.5, 32.5]), (0, [40, 40])]:
        start = hoy - timedelta(days=days_ago)
        sid = uuid.uuid4()
        db.add(WorkoutSession(id=sid, socio_id=yo.id, plan_id=plan.id, iniciada_en=start))
        await db.flush()
        for n, kg in enumerate(kgs, start=1):
            db.add(
                SetLog(
                    id=uuid.uuid4(),
                    session_id=sid,
                    exercise_id=press.id,
                    n_serie=n,
                    peso_kg=Decimal(str(kg)),
                    reps=5,
                    hecha_en=start,
                )
            )
    await db.commit()

    r = await client.get("/api/v1/me/progress?tz=UTC", headers=await login(client, yo.email))
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["objetivo_semana"] == 3
    assert len(body["semanas"]) == 8
    assert body["semanas"][-1]["sesiones"] == 1
    ejercicio = body["ejercicios"][0]
    assert ejercicio["nombre"] == "Press de banca"
    mejores = [s["mejor_kg"] for s in ejercicio["semanas"]]
    assert len(mejores) == 8
    assert [m for m in mejores if m is not None] == ["35.00", "37.50", "40.00"]
    assert (ejercicio["mejor_kg"], ejercicio["ganancia_kg"]) == ("40.00", "5.00")


async def test_today_counts_sessions_from_any_phone(
    client: AsyncClient, db: AsyncSession, gym: Gym, plan: Plan
) -> None:
    """La semana de Hoy sale del servidor: incluye lo entrenado desde otro teléfono."""
    yo = await member(db, gym, "yo@example.com")
    await assign(db, gym, plan, yo)
    db.add(
        WorkoutSession(
            id=uuid.uuid4(), socio_id=yo.id, plan_id=plan.id, iniciada_en=datetime.now(UTC)
        )
    )
    await db.commit()
    body = (
        await client.get("/api/v1/me/today?tz=UTC", headers=await login(client, yo.email))
    ).json()
    assert body["semana"]["hechas"] == 1
