"""Plan del socio para guardar en el teléfono, sincronización y resumen de la semana."""

import uuid
from datetime import datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo

from pydantic import BaseModel, ValidationError
from sqlalchemy import func, select
from sqlalchemy.dialects import postgresql, sqlite
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import as_utc, utcnow
from app.models.training import Exercise, Plan, PlanAssignment
from app.models.user import User
from app.models.workouts import SetLog, WorkoutSession
from app.schemas.workouts import (
    LastSet,
    MyPlan,
    MyPlanExercise,
    Rejected,
    SessionIn,
    SetIn,
    SyncIn,
    SyncOut,
    TodayOut,
    TodayPlan,
    Week,
)

SESSION_TAKEN = "Ese id de sesión ya está en uso"
SET_TAKEN = "Ese id de serie ya está en uso"
NO_SESSION = "La sesión no existe o no es tuya"
NO_EXERCISE = "El ejercicio ya no existe en tu gimnasio"


async def current_plan(db: AsyncSession, socio: User) -> Plan | None:
    plan: Plan | None = await db.scalar(
        select(Plan)
        .join(PlanAssignment, PlanAssignment.plan_id == Plan.id)
        .where(
            PlanAssignment.socio_id == socio.id,
            PlanAssignment.hasta.is_(None),
            Plan.gym_id == socio.gym_id,
        )
    )
    return plan


# --- GET /me/plan -----------------------------------------------------------------


async def my_plan(db: AsyncSession, socio: User) -> MyPlan | None:
    plan = await current_plan(db, socio)
    if plan is None:
        return None
    last = await _last_sets(db, socio.id, [r.exercise_id for r in plan.ejercicios])
    return MyPlan(
        id=plan.id,
        nombre=plan.nombre,
        sesiones_por_semana=plan.sesiones_por_semana,
        ejercicios=[
            MyPlanExercise(
                id=r.id,
                exercise_id=r.exercise_id,
                nombre=r.exercise.nombre,
                grupo_muscular=r.exercise.grupo_muscular,
                equipo=r.exercise.equipo,
                orden=r.orden,
                series=r.series,
                reps=r.reps,
                peso_objetivo_kg=r.peso_objetivo_kg,
                ultima=last.get(r.exercise_id),
            )
            for r in plan.ejercicios
        ],
    )


async def _last_sets(
    db: AsyncSession, socio_id: uuid.UUID, exercise_ids: list[uuid.UUID]
) -> dict[uuid.UUID, LastSet]:
    """Última serie registrada de cada ejercicio (la más reciente por `hecha_en`)."""
    if not exercise_ids:
        return {}
    ranked = (
        select(
            SetLog.exercise_id,
            SetLog.peso_kg,
            SetLog.reps,
            func.row_number()
            .over(
                partition_by=SetLog.exercise_id,
                order_by=(SetLog.hecha_en.desc(), SetLog.n_serie.desc()),
            )
            .label("n"),
        )
        .join(WorkoutSession, WorkoutSession.id == SetLog.session_id)
        .where(WorkoutSession.socio_id == socio_id, SetLog.exercise_id.in_(exercise_ids))
        .subquery()
    )
    rows = await db.execute(
        select(ranked.c.exercise_id, ranked.c.peso_kg, ranked.c.reps).where(ranked.c.n == 1)
    )
    return {eid: LastSet(peso_kg=kg, reps=reps) for eid, kg, reps in rows}


# --- GET /me/today ----------------------------------------------------------------


async def today(db: AsyncSession, socio: User, tz: ZoneInfo) -> TodayOut:
    plan = await current_plan(db, socio)
    local_today = utcnow().astimezone(tz).date()
    monday = local_today - timedelta(days=local_today.weekday())
    week_start = datetime.combine(monday, datetime.min.time(), tzinfo=tz)

    started = await db.scalars(
        select(WorkoutSession.iniciada_en).where(
            WorkoutSession.socio_id == socio.id,
            WorkoutSession.iniciada_en >= week_start,
            WorkoutSession.iniciada_en < week_start + timedelta(days=7),
        )
    )
    days = sorted({as_utc(t).astimezone(tz).date() for t in started})
    last = await db.scalar(
        select(func.max(WorkoutSession.iniciada_en)).where(WorkoutSession.socio_id == socio.id)
    )
    return TodayOut(
        plan=TodayPlan(
            id=plan.id,
            nombre=plan.nombre,
            sesiones_por_semana=plan.sesiones_por_semana,
            num_ejercicios=len(plan.ejercicios),
        )
        if plan
        else None,
        semana=Week(
            inicio=monday,
            dias_con_sesion=days,
            hechas=len(days),
            objetivo=plan.sesiones_por_semana if plan else 0,
        ),
        ultima_sesion=as_utc(last) if last else None,
    )


# --- POST /sync -------------------------------------------------------------------


async def sync(db: AsyncSession, socio: User, batch: SyncIn) -> SyncOut:
    """Guarda lo que mandó el teléfono. Idempotente: reenviar el mismo lote no cambia nada.

    Nunca borra nada y nunca toca filas de otro socio: un id que ya usa otro socio se
    rechaza. Las series pueden llegar en cualquier orden y en envíos posteriores a su
    sesión, siempre que la sesión ya esté en el servidor o venga en el mismo lote.
    """
    rejected: list[Rejected] = []
    sesiones = _validate(batch.sesiones, SessionIn, rejected)
    series = _validate(batch.series, SetIn, rejected)

    # 1. Sesiones.
    session_ids = [s.id for s in sesiones]
    owners = await _owners(db, WorkoutSession.id, WorkoutSession.socio_id, session_ids)
    valid_plans = await _plans_of_gym(db, socio.gym_id, [s.plan_id for s in sesiones])
    session_rows: dict[uuid.UUID, dict[str, Any]] = {}
    for s in sesiones:
        if owners.get(s.id, socio.id) != socio.id:
            rejected.append(Rejected(id=s.id, motivo=SESSION_TAKEN))
            continue
        session_rows[s.id] = {
            "id": s.id,
            "socio_id": socio.id,
            "plan_id": s.plan_id if s.plan_id in valid_plans else None,
            "iniciada_en": s.iniciada_en,
            "terminada_en": s.terminada_en,
            "recibida_en": utcnow(),
        }
    if session_rows:
        await _upsert_sessions(db, list(session_rows.values()))

    # 2. Series: su sesión tiene que ser de este socio y el ejercicio de su gimnasio.
    my_sessions = set(
        await db.scalars(
            select(WorkoutSession.id).where(
                WorkoutSession.socio_id == socio.id,
                WorkoutSession.id.in_({s.session_id for s in series}),
            )
        )
    )
    exercises = set(
        await db.scalars(
            select(Exercise.id).where(
                Exercise.gym_id == socio.gym_id,
                Exercise.id.in_({s.exercise_id for s in series}),
            )
        )
    )
    set_owners = await _set_owners(db, [s.id for s in series])
    set_rows: dict[uuid.UUID, dict[str, Any]] = {}
    for x in series:
        if x.session_id not in my_sessions:
            rejected.append(Rejected(id=x.id, motivo=NO_SESSION))
        elif set_owners.get(x.id, x.session_id) != x.session_id:
            rejected.append(Rejected(id=x.id, motivo=SET_TAKEN))
        elif x.exercise_id not in exercises:
            rejected.append(Rejected(id=x.id, motivo=NO_EXERCISE))
        else:
            set_rows[x.id] = x.model_dump()
    if set_rows:
        await _upsert_sets(db, list(set_rows.values()))

    await db.commit()
    return SyncOut(sesiones=list(session_rows), series=list(set_rows), rechazadas=rejected)


def _validate[M: BaseModel](
    items: list[dict[str, Any]], model: type[M], rejected: list[Rejected]
) -> list[M]:
    """Valida cada elemento. Los inválidos con id legible van a `rejected`; sin id, se ignoran."""
    valid: list[M] = []
    for item in items:
        try:
            valid.append(model.model_validate(item))
        except ValidationError as e:
            try:
                item_id = uuid.UUID(str(item.get("id")))
            except ValueError:
                continue
            fields = sorted({str(err["loc"][0]) for err in e.errors() if err["loc"]})
            rejected.append(Rejected(id=item_id, motivo=f"Datos no válidos: {', '.join(fields)}"))
    return valid


async def _owners(
    db: AsyncSession, id_col: Any, owner_col: Any, ids: list[uuid.UUID]
) -> dict[uuid.UUID, uuid.UUID]:
    if not ids:
        return {}
    rows = await db.execute(select(id_col, owner_col).where(id_col.in_(ids)))
    return {row[0]: row[1] for row in rows}


async def _set_owners(db: AsyncSession, ids: list[uuid.UUID]) -> dict[uuid.UUID, uuid.UUID]:
    """Sesión a la que ya pertenece cada id de serie existente."""
    return await _owners(db, SetLog.id, SetLog.session_id, ids)


async def _plans_of_gym(
    db: AsyncSession, gym_id: uuid.UUID, plan_ids: list[uuid.UUID | None]
) -> set[uuid.UUID]:
    wanted = {p for p in plan_ids if p is not None}
    if not wanted:
        return set()
    return set(await db.scalars(select(Plan.id).where(Plan.gym_id == gym_id, Plan.id.in_(wanted))))


def _insert(db: AsyncSession, table: Any) -> Any:
    """`INSERT ... ON CONFLICT` del dialecto en uso (PostgreSQL en la app, SQLite en tests)."""
    dialect = db.get_bind().dialect.name
    return (postgresql.insert if dialect == "postgresql" else sqlite.insert)(table)


async def _upsert_sessions(db: AsyncSession, rows: list[dict[str, Any]]) -> None:
    stmt = _insert(db, WorkoutSession).values(rows)
    current = WorkoutSession.__table__.c
    await db.execute(
        stmt.on_conflict_do_update(
            index_elements=[current.id],
            # Una copia vieja (sin terminar) no reabre una sesión ya terminada.
            set_={"terminada_en": func.coalesce(stmt.excluded.terminada_en, current.terminada_en)},
            where=current.socio_id == stmt.excluded.socio_id,
        )
    )


async def _upsert_sets(db: AsyncSession, rows: list[dict[str, Any]]) -> None:
    stmt = _insert(db, SetLog).values(rows)
    current = SetLog.__table__.c
    await db.execute(
        stmt.on_conflict_do_update(
            index_elements=[current.id],
            set_={
                "peso_kg": stmt.excluded.peso_kg,
                "reps": stmt.excluded.reps,
                "hecha_en": stmt.excluded.hecha_en,
            },
            where=current.session_id == stmt.excluded.session_id,
        )
    )
