"""Reporte de un socio: indicadores, gráficas de asistencia y progreso, y últimas sesiones.

Lo ven el admin y los entrenadores del gimnasio. Solo el admin ve a los socios dados de baja y
puede darlos de baja, reactivarlos o asignarles entrenador.
"""

import uuid
from datetime import date, datetime
from typing import Annotated, Literal
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Form, HTTPException, Request, Response, status

from app.core.config import get_settings
from app.core.deps import Db
from app.models.user import Role
from app.services import stats, training
from app.web import charts
from app.web.render import redirect, render
from app.web.session import PanelUser
from app.web.stats import AdminUser
from app.web.training import Csrf

router = APIRouter()

MONTHS = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"]
STATUS = {"active": "Activo", "away": "Sin asistir", "noplan": "Sin plan"}


def short_date(d: date) -> str:
    return f"{d.day} {MONTHS[d.month - 1]}"


def long_date(moment: datetime, zone: ZoneInfo) -> str:
    local = moment.astimezone(zone)
    return f"{short_date(local.date())} {local.year} · {local:%H:%M}"


def minutes(start: datetime, end: datetime | None) -> int | None:
    if end is None or end <= start:
        return None
    return round((end - start).total_seconds() / 60)


@router.get("/socios/{socio_id}")
async def member_report(request: Request, socio_id: uuid.UUID, user: PanelUser, db: Db) -> Response:
    is_admin = user.rol == Role.ADMIN
    zone = ZoneInfo(get_settings().timezone)
    try:
        row = await training.get_member(
            db, user.gym_id, socio_id, activo=None if is_admin else True
        )
    except training.NotFound:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No encontrado") from None
    socio = row.user
    me = (await stats.member_stats(db, user.gym_id, tz=zone, only=socio.id, activo=None))[0]
    progress = await stats.progress(db, socio, tz=zone, any_exercise=True)

    attendance = charts.bar_chart(
        [(short_date(monday), days) for monday, days in progress.weeks],
        progress.target_week or None,
    )
    exercises = [
        (
            e,
            charts.line_chart([(short_date(w.start), w.best_kg) for w in e.weeks]),
            next((w.best_kg for w in e.weeks if w.best_kg is not None), None),
            next((w.best_kg for w in reversed(e.weeks) if w.best_kg is not None), None),
        )
        for e in progress.exercises
        if e.best_kg is not None
    ]
    sessions = [
        (long_date(s.started, zone), minutes(s.started, s.ended), s.sets)
        for s in await stats.recent_sessions(db, socio.id)
    ]
    return render(
        request,
        "socio.html",
        user,
        title=socio.nombre,
        active="admin_socios" if is_admin else "socios",
        socio=socio,
        me=me,
        status_label="Inactivo" if not socio.activo else STATUS[me.status],
        since=short_date(socio.creado_en.astimezone(zone).date()) + f" {socio.creado_en.year}",
        progress=progress,
        ring=charts.ring(me.adherence),
        attendance=attendance,
        exercises=exercises,
        sessions=sessions,
        plans=await training.list_plans(db, user.gym_id),
        coaches=await training.list_coaches(db, user.gym_id) if is_admin else [],
        is_admin=is_admin,
    )


def _not_found() -> HTTPException:
    return HTTPException(status.HTTP_404_NOT_FOUND, "No encontrado")


@router.post("/socios/{socio_id}/estado", dependencies=Csrf)
async def member_set_status(
    socio_id: uuid.UUID, user: AdminUser, db: Db, activo: Annotated[Literal["0", "1"], Form()]
) -> Response:
    """Da de baja (`activo=0`) o reactiva (`activo=1`) a un socio. Solo el admin."""
    try:
        await training.set_member_active(db, user.gym_id, socio_id, activo == "1")
    except training.NotFound:
        raise _not_found() from None
    message = "Socio reactivado" if activo == "1" else "Socio desactivado"
    return redirect(f"/panel/socios/{socio_id}", flash=message)


@router.post("/socios/{socio_id}/entrenador", dependencies=Csrf)
async def member_set_coach(
    socio_id: uuid.UUID, user: AdminUser, db: Db, entrenador_id: Annotated[str, Form()] = ""
) -> Response:
    """Asigna el entrenador elegido al socio; vacío lo deja sin entrenador. Solo el admin."""
    try:
        coach = uuid.UUID(entrenador_id) if entrenador_id else None
        await training.set_member_coach(db, user.gym_id, socio_id, coach)
    except (training.NotFound, ValueError):
        raise _not_found() from None
    return redirect(f"/panel/socios/{socio_id}", flash="Entrenador actualizado")
