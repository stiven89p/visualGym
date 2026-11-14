"""Estadísticas para el panel (administradores) y progreso del socio."""

import uuid
from typing import Annotated
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.core.config import get_settings
from app.core.deps import Admin, Db, require_role
from app.models.user import Role, User
from app.schemas.stats import (
    AwayMember,
    DayOut,
    ExerciseProgressOut,
    NoticeOut,
    OverviewOut,
    ProgressOut,
    WeekBestOut,
    WeekCount,
)
from app.services import stats, training

router = APIRouter()

Member = Annotated[User, Depends(require_role(Role.SOCIO))]


def gym_zone() -> ZoneInfo:
    return ZoneInfo(get_settings().timezone)


def zone(tz: str) -> ZoneInfo:
    try:
        return ZoneInfo(tz)
    except (ZoneInfoNotFoundError, ValueError):
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT, "Zona horaria no válida"
        ) from None


@router.get("/stats/overview", response_model=OverviewOut, tags=["estadísticas"])
async def overview(user: Admin, db: Db) -> OverviewOut:
    """Resumen del gimnasio en los últimos 7 días (para administradores)."""
    o = await stats.overview(db, user.gym_id, tz=gym_zone())
    noticed = await stats.recently_noticed(db, user.gym_id)
    return OverviewOut(
        socios=o.members,
        activos=o.active,
        hoy=o.today,
        adherencia=o.adherence,
        dias=[DayOut(dia=d.day, socios=d.members) for d in o.days],
        sin_asistir=[
            AwayMember(
                id=r.user.id,
                nombre=r.user.nombre,
                dias_sin_asistir=r.days_away,
                entrenador=r.coach,
                aviso_reciente=r.user.id in noticed,
            )
            for r in o.away
        ],
    )


@router.post(
    "/members/{socio_id}/notice",
    response_model=NoticeOut,
    status_code=status.HTTP_201_CREATED,
    tags=["socios"],
)
async def send_notice(socio_id: uuid.UUID, user: Admin, db: Db) -> NoticeOut:
    """Registra un aviso de inactividad para el socio."""
    try:
        notice = await stats.send_notice(db, user.gym_id, user, socio_id)
    except training.NotFound:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No encontrado") from None
    return NoticeOut(
        id=notice.id, socio_id=notice.socio_id, tipo=notice.tipo, creado_en=notice.creado_en
    )


@router.get("/me/progress", response_model=ProgressOut, tags=["socio"])
async def my_progress(
    user: Member, db: Db, tz: Annotated[str, Query(max_length=64)] = "UTC"
) -> ProgressOut:
    """Sesiones del mes, adherencia, asistencia de las últimas 8 semanas y mejor marca semanal."""
    p = await stats.progress(db, user, tz=zone(tz))
    return ProgressOut(
        sesiones_mes=p.sessions_month,
        objetivo_mes=p.target_month,
        adherencia=p.adherence,
        objetivo_semana=p.target_week,
        semanas=[WeekCount(inicio=m, sesiones=n) for m, n in p.weeks],
        ejercicios=[
            ExerciseProgressOut(
                exercise_id=e.exercise_id,
                nombre=e.name,
                semanas=[WeekBestOut(inicio=w.start, mejor_kg=w.best_kg) for w in e.weeks],
                mejor_kg=e.best_kg,
                ganancia_kg=e.gain_kg,
            )
            for e in p.exercises
        ],
    )
