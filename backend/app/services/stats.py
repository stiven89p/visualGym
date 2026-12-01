"""Progreso y estadísticas. Nada se guarda: todo se calcula a partir de las sesiones.

- Adherencia: días entrenados en las últimas 4 semanas ÷ sesiones previstas por el plan en ese
  periodo (desde la asignación si es más reciente, mínimo una semana), con tope en 100 %.
- Estado: «noplan» sin plan vigente; «away» más de 10 días sin entrenar (o sin estrenarse desde
  que se inscribió); «active» el resto.
- Los días se cuentan en la zona horaria indicada (la del gimnasio en el panel, la del teléfono
  en la app).
"""

import uuid
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from typing import Literal
from zoneinfo import ZoneInfo

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import as_utc, utcnow
from app.models.notices import NOTICE_INACTIVITY, Notice
from app.models.training import Exercise, Plan, PlanAssignment
from app.models.user import User
from app.models.workouts import SetLog, WorkoutSession
from app.services import training

WINDOW = timedelta(days=28)
AWAY_AFTER = timedelta(days=10)
LOW_ADHERENCE = 70
NOTICE_COOLDOWN = timedelta(days=7)
PROGRESS_WEEKS = 8

Status = Literal["active", "away", "noplan"]


@dataclass
class MemberStats:
    user: User
    plan: Plan | None
    last_session: datetime | None
    adherence: int | None  # %; None si no tiene plan
    status: Status
    days_away: int | None  # días desde su última sesión
    coach: str | None = None


def _local_date(moment: datetime, tz: ZoneInfo) -> date:
    return as_utc(moment).astimezone(tz).date()


def _start_of(day: date, tz: ZoneInfo) -> datetime:
    return datetime.combine(day, time.min, tzinfo=tz)


def adherence(
    days_trained: set[date],
    sessions_per_week: int,
    assigned_since: date,
    now: datetime,
    tz: ZoneInfo,
) -> int:
    window_start = max(now - WINDOW, _start_of(assigned_since, tz))
    window_days = max(7, (now - window_start).days)
    expected = sessions_per_week * window_days / 7
    done = sum(1 for d in days_trained if d >= _local_date(window_start, tz))
    return min(100, round(done / expected * 100)) if expected else 0


async def member_stats(
    db: AsyncSession,
    gym_id: uuid.UUID,
    *,
    now: datetime | None = None,
    tz: ZoneInfo,
    q: str | None = None,
    only: uuid.UUID | None = None,
    activo: bool | None = True,
) -> list[MemberStats]:
    now = now or utcnow()
    rows = await training.list_members(db, gym_id, q=q, activo=activo)
    if only is not None:
        rows = [r for r in rows if r.user.id == only]
    ids = [r.user.id for r in rows]
    if not ids:
        return []

    recent: dict[uuid.UUID, set[date]] = defaultdict(set)
    for socio_id, started in await db.execute(
        select(WorkoutSession.socio_id, WorkoutSession.iniciada_en).where(
            WorkoutSession.socio_id.in_(ids), WorkoutSession.iniciada_en >= now - WINDOW
        )
    ):
        recent[socio_id].add(_local_date(started, tz))
    last = dict(
        (
            await db.execute(
                select(WorkoutSession.socio_id, func.max(WorkoutSession.iniciada_en))
                .where(WorkoutSession.socio_id.in_(ids))
                .group_by(WorkoutSession.socio_id)
            )
        ).all()
    )
    since = dict(
        (
            await db.execute(
                select(PlanAssignment.socio_id, PlanAssignment.desde).where(
                    PlanAssignment.socio_id.in_(ids), PlanAssignment.hasta.is_(None)
                )
            )
        ).all()
    )
    coach_ids = {r.user.entrenador_id for r in rows if r.user.entrenador_id}
    coaches = (
        dict((await db.execute(select(User.id, User.nombre).where(User.id.in_(coach_ids)))).all())
        if coach_ids
        else {}
    )

    result = []
    for r in rows:
        last_at = as_utc(last[r.user.id]) if r.user.id in last else None
        reference = last_at or as_utc(r.user.creado_en)
        if r.plan is None:
            status: Status = "noplan"
        elif now - reference > AWAY_AFTER:
            status = "away"
        else:
            status = "active"
        result.append(
            MemberStats(
                user=r.user,
                plan=r.plan,
                last_session=last_at,
                adherence=adherence(
                    recent[r.user.id], r.plan.sesiones_por_semana, since[r.user.id], now, tz
                )
                if r.plan and r.user.id in since
                else None,
                status=status,
                days_away=(now - last_at).days if last_at else None,
                coach=coaches.get(r.user.entrenador_id) if r.user.entrenador_id else None,
            )
        )
    return result


def filter_members(rows: list[MemberStats], filtro: str | None) -> list[MemberStats]:
    match filtro:
        case "low":
            return [r for r in rows if r.adherence is not None and r.adherence < LOW_ADHERENCE]
        case "noplan" | "away" | "active":
            return [r for r in rows if r.status == filtro]
        case _:
            return rows


# --- Resumen del gimnasio ---------------------------------------------------------------


@dataclass
class DayCount:
    day: date
    members: int


@dataclass
class Overview:
    members: int
    active: int
    today: int  # socios distintos que entrenaron hoy
    adherence: int | None  # media de los socios con plan
    days: list[DayCount]  # últimos 7 días, el último es hoy
    away: list[MemberStats] = field(default_factory=list)  # de más días a menos


async def overview(
    db: AsyncSession, gym_id: uuid.UUID, *, now: datetime | None = None, tz: ZoneInfo
) -> Overview:
    now = now or utcnow()
    rows = await member_stats(db, gym_id, now=now, tz=tz)
    today = _local_date(now, tz)
    first = today - timedelta(days=6)

    per_day: dict[date, set[uuid.UUID]] = defaultdict(set)
    if rows:
        for socio_id, started in await db.execute(
            select(WorkoutSession.socio_id, WorkoutSession.iniciada_en).where(
                WorkoutSession.socio_id.in_([r.user.id for r in rows]),
                WorkoutSession.iniciada_en >= _start_of(first, tz),
            )
        ):
            per_day[_local_date(started, tz)].add(socio_id)

    with_plan = [r.adherence for r in rows if r.adherence is not None]
    away = sorted(
        (r for r in rows if r.status == "away"),
        key=lambda r: r.days_away if r.days_away is not None else 10_000,
        reverse=True,
    )
    return Overview(
        members=len(rows),
        active=sum(1 for r in rows if r.status == "active"),
        today=len(per_day[today]),
        adherence=round(sum(with_plan) / len(with_plan)) if with_plan else None,
        days=[DayCount(d, len(per_day[d])) for d in (first + timedelta(i) for i in range(7))],
        away=away,
    )


# --- Avisos -----------------------------------------------------------------------------


async def send_notice(
    db: AsyncSession, gym_id: uuid.UUID, sender: User, socio_id: uuid.UUID
) -> Notice:
    socio = (await training.get_member(db, gym_id, socio_id)).user  # NotFound si no es de aquí
    notice = Notice(gym_id=gym_id, socio_id=socio.id, enviado_por=sender.id, tipo=NOTICE_INACTIVITY)
    db.add(notice)
    await db.commit()
    return notice


async def recently_noticed(
    db: AsyncSession, gym_id: uuid.UUID, *, now: datetime | None = None
) -> set[uuid.UUID]:
    """Socios a los que se envió un aviso en los últimos 7 días."""
    now = now or utcnow()
    return set(
        await db.scalars(
            select(Notice.socio_id).where(
                Notice.gym_id == gym_id, Notice.creado_en >= now - NOTICE_COOLDOWN
            )
        )
    )


# --- Progreso del socio -----------------------------------------------------------------


@dataclass
class WeekBest:
    start: date
    best_kg: Decimal | None


@dataclass
class ExerciseProgress:
    exercise_id: uuid.UUID
    name: str
    weeks: list[WeekBest]
    best_kg: Decimal | None
    gain_kg: Decimal | None


@dataclass
class Progress:
    sessions_month: int
    target_month: int
    adherence: int | None
    target_week: int
    weeks: list[tuple[date, int]]  # (lunes, días entrenados)
    exercises: list[ExerciseProgress]


async def progress(
    db: AsyncSession,
    socio: User,
    *,
    tz: ZoneInfo,
    now: datetime | None = None,
    any_exercise: bool = False,
) -> Progress:
    """Progreso del socio en las últimas semanas.

    Los ejercicios son los de su plan vigente. Con `any_exercise` y sin plan (el reporte del
    panel), son los ejercicios en los que registró peso en ese periodo.
    """
    now = now or utcnow()
    today = _local_date(now, tz)
    monday = today - timedelta(days=today.weekday())
    mondays = [monday - timedelta(weeks=PROGRESS_WEEKS - 1 - i) for i in range(PROGRESS_WEEKS)]
    first_day = min(mondays[0], today.replace(day=1))

    starts = [
        _local_date(t, tz)
        for t in await db.scalars(
            select(WorkoutSession.iniciada_en).where(
                WorkoutSession.socio_id == socio.id,
                WorkoutSession.iniciada_en >= _start_of(first_day, tz),
            )
        )
    ]
    days = set(starts)
    week_of = {m + timedelta(days=i): m for m in mondays for i in range(7)}
    per_week: dict[date, int] = defaultdict(int)
    for d in days:
        if d in week_of:
            per_week[week_of[d]] += 1

    me = next(
        iter(
            await member_stats(db, socio.gym_id, now=now, tz=tz, only=socio.id, activo=socio.activo)
        ),
        None,
    )
    plan = me.plan if me else None

    exercises: list[ExerciseProgress] = []
    if plan is not None or any_exercise:
        best: dict[tuple[uuid.UUID, date], Decimal] = {}
        for exercise_id, kg, done_at in await db.execute(
            select(SetLog.exercise_id, SetLog.peso_kg, SetLog.hecha_en)
            .join(WorkoutSession, WorkoutSession.id == SetLog.session_id)
            .where(
                WorkoutSession.socio_id == socio.id,
                SetLog.hecha_en >= _start_of(mondays[0], tz),
                SetLog.peso_kg.is_not(None),
            )
        ):
            week = week_of.get(_local_date(done_at, tz))
            if week is None:
                continue
            key = (exercise_id, week)
            if kg is not None and (key not in best or kg > best[key]):
                best[key] = kg
        if plan is not None:
            chosen = [(row.exercise_id, row.exercise.nombre) for row in plan.ejercicios]
        else:
            ids = {exercise_id for exercise_id, _ in best}
            chosen = []
            if ids:
                stmt = select(Exercise.id, Exercise.nombre).where(Exercise.id.in_(ids))
                chosen = sorted(((i, n) for i, n in await db.execute(stmt)), key=lambda p: p[1])
        for exercise_id, name in chosen:
            weeks = [WeekBest(m, best.get((exercise_id, m))) for m in mondays]
            values = [w.best_kg for w in weeks if w.best_kg is not None]
            exercises.append(
                ExerciseProgress(
                    exercise_id=exercise_id,
                    name=name,
                    weeks=weeks,
                    best_kg=max(values) if values else None,
                    gain_kg=values[-1] - values[0] if len(values) > 1 else None,
                )
            )

    per_week_target = plan.sesiones_por_semana if plan else 0
    return Progress(
        sessions_month=sum(1 for d in days if d >= today.replace(day=1)),
        target_month=per_week_target * 4,
        adherence=me.adherence if me else None,
        target_week=per_week_target,
        weeks=[(m, per_week[m]) for m in mondays],
        exercises=exercises,
    )


@dataclass
class SessionSummary:
    started: datetime
    ended: datetime | None
    sets: int


async def recent_sessions(
    db: AsyncSession, socio_id: uuid.UUID, *, limit: int = 10
) -> list[SessionSummary]:
    """Últimas sesiones del socio, la más reciente primero, con cuántas series tuvo."""
    stmt = (
        select(WorkoutSession.iniciada_en, WorkoutSession.terminada_en, func.count(SetLog.id))
        .outerjoin(SetLog, SetLog.session_id == WorkoutSession.id)
        .where(WorkoutSession.socio_id == socio_id)
        .group_by(WorkoutSession.id, WorkoutSession.iniciada_en, WorkoutSession.terminada_en)
        .order_by(WorkoutSession.iniciada_en.desc())
        .limit(limit)
    )
    return [
        SessionSummary(as_utc(start), as_utc(end) if end else None, sets)
        for start, end, sets in await db.execute(stmt)
    ]
