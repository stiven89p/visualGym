"""Servicios del reporte del socio: socios inactivos, entrenador asignado y últimas sesiones."""

import uuid
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Gym, Role, User, WorkoutSession
from app.models.training import MuscleGroup
from app.models.workouts import SetLog
from app.services import auth, stats, training
from tests.conftest import make_user

ZONE = ZoneInfo("America/Bogota")


@pytest.fixture
async def socio(db: AsyncSession, gym: Gym) -> User:
    return await make_user(db, gym, Role.SOCIO, "socio@example.com")


async def add_session(
    db: AsyncSession, socio: User, days_ago: float, sets: int = 0, kg: Decimal | None = None
) -> WorkoutSession:
    start = datetime.now(UTC) - timedelta(days=days_ago)
    session = WorkoutSession(
        id=uuid.uuid4(), socio_id=socio.id, iniciada_en=start, terminada_en=start
    )
    db.add(session)
    if sets:
        exercise = await training.create_exercise(
            db,
            socio.gym_id,
            nombre=f"Ejercicio {uuid.uuid4().hex[:6]}",
            grupo=MuscleGroup.PECHO,
            equipo="Barra",
        )
        for n in range(1, sets + 1):
            db.add(
                SetLog(
                    id=uuid.uuid4(),
                    session_id=session.id,
                    exercise_id=exercise.id,
                    n_serie=n,
                    peso_kg=kg,
                    reps=10,
                    hecha_en=start,
                )
            )
    await db.commit()
    return session


async def test_inactive_member_is_hidden_but_loadable(
    db: AsyncSession, gym: Gym, socio: User
) -> None:
    await training.set_member_active(db, gym.id, socio.id, False)
    assert await training.list_members(db, gym.id) == []
    assert (await training.get_member(db, gym.id, socio.id, activo=None)).user.id == socio.id
    assert [r.user.id for r in await training.list_members(db, gym.id, activo=False)] == [socio.id]
    with pytest.raises(training.NotFound):
        await training.get_member(db, gym.id, socio.id)


async def test_deactivate_revokes_refresh_tokens(db: AsyncSession, gym: Gym, socio: User) -> None:
    pair = await auth.issue_tokens(db, socio)
    await training.set_member_active(db, gym.id, socio.id, False)
    assert await auth.rotate_refresh_token(db, pair.refresh_token) is None


async def test_reactivate_restores_member(db: AsyncSession, gym: Gym, socio: User) -> None:
    await training.set_member_active(db, gym.id, socio.id, False)
    await training.set_member_active(db, gym.id, socio.id, True)
    assert [r.user.id for r in await training.list_members(db, gym.id)] == [socio.id]


async def test_set_member_active_ignores_other_gym(
    db: AsyncSession, gym: Gym, other_gym: Gym, socio: User
) -> None:
    with pytest.raises(training.NotFound):
        await training.set_member_active(db, other_gym.id, socio.id, False)


async def test_set_coach_rejects_other_gym_and_non_coach(
    db: AsyncSession, gym: Gym, other_gym: Gym, socio: User
) -> None:
    coach = await make_user(db, gym, Role.ENTRENADOR, "coach@example.com")
    foreign = await make_user(db, other_gym, Role.ENTRENADOR, "coach@titan.com")
    other_member = await make_user(db, gym, Role.SOCIO, "otro@example.com")

    await training.set_member_coach(db, gym.id, socio.id, coach.id)
    assert (await training.get_member(db, gym.id, socio.id)).user.entrenador_id == coach.id
    for wrong in (foreign.id, other_member.id):
        with pytest.raises(training.NotFound):
            await training.set_member_coach(db, gym.id, socio.id, wrong)
    await training.set_member_coach(db, gym.id, socio.id, None)
    assert (await training.get_member(db, gym.id, socio.id)).user.entrenador_id is None


async def test_list_coaches_only_active_trainers_of_the_gym(
    db: AsyncSession, gym: Gym, other_gym: Gym, socio: User
) -> None:
    b = await make_user(db, gym, Role.ENTRENADOR, "beto@example.com")
    a = await make_user(db, gym, Role.ENTRENADOR, "ana@example.com")
    gone = await make_user(db, gym, Role.ENTRENADOR, "zoe@example.com")
    gone.activo = False
    await make_user(db, other_gym, Role.ENTRENADOR, "titan@example.com")
    await db.commit()
    assert [c.id for c in await training.list_coaches(db, gym.id)] == [a.id, b.id]


async def test_recent_sessions_order_limit_and_counts(db: AsyncSession, socio: User) -> None:
    for day in range(12):
        await add_session(db, socio, day + 1)
    newest = await add_session(db, socio, 0.5, sets=3, kg=Decimal(20))
    rows = await stats.recent_sessions(db, socio.id)
    assert len(rows) == 10
    assert rows[0].started == newest.iniciada_en
    assert rows[0].sets == 3
    assert rows[1].sets == 0


async def test_progress_any_exercise_without_plan(db: AsyncSession, socio: User) -> None:
    await add_session(db, socio, 1, sets=2, kg=Decimal(40))
    assert (await stats.progress(db, socio, tz=ZONE)).exercises == []
    report = await stats.progress(db, socio, tz=ZONE, any_exercise=True)
    assert len(report.exercises) == 1
    assert report.exercises[0].best_kg == Decimal(40)


async def test_progress_of_inactive_member_keeps_plan(
    db: AsyncSession, gym: Gym, socio: User
) -> None:
    coach = await make_user(db, gym, Role.ENTRENADOR, "coach@example.com")
    plan = await training.create_plan(
        db, gym.id, creado_por=coach.id, nombre="Fuerza", sesiones_por_semana=3
    )
    await training.assign_plan(db, gym.id, plan.id, socio.id)
    await training.set_member_active(db, gym.id, socio.id, False)
    await db.refresh(socio)
    assert (await stats.progress(db, socio, tz=ZONE)).target_week == 3
