"""Pantallas del administrador: Resumen del gimnasio, Socios y avisos a socios inactivos."""

import uuid
from typing import Annotated, Literal
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, Form, HTTPException, Request, Response, status

from app.core.config import get_settings
from app.core.deps import Db
from app.models.user import Role, User
from app.services import stats, training
from app.web import session
from app.web.render import redirect, render
from app.web.session import PanelUser

router = APIRouter()

MAX_SEARCH = 100
STATES = {
    "": "Todos",
    "active": "Activos",
    "away": "Sin asistir",
    "noplan": "Sin plan",
    "inactive": "Inactivos",
}


async def require_admin(user: PanelUser) -> User:
    if user.rol != Role.ADMIN:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Solo para administradores")
    return user


AdminUser = Annotated[User, Depends(require_admin)]


def gym_zone() -> ZoneInfo:
    return ZoneInfo(get_settings().timezone)


@router.get("/resumen")
async def overview_page(request: Request, user: AdminUser, db: Db) -> Response:
    o = await stats.overview(db, user.gym_id, tz=gym_zone())
    peak = max(o.days, key=lambda d: d.members) if any(d.members for d in o.days) else None
    return render(
        request,
        "resumen.html",
        user,
        title="Resumen",
        active="resumen",
        o=o,
        peak=peak,
        top=max((d.members for d in o.days), default=0) or 1,
        noticed=await stats.recently_noticed(db, user.gym_id),
    )


@router.get("/admin/socios")
async def admin_members_page(
    request: Request, user: AdminUser, db: Db, estado: str = "", q: str = ""
) -> Response:
    estado = estado if estado in STATES else ""
    q = q[:MAX_SEARCH]
    everyone = await stats.member_stats(db, user.gym_id, tz=gym_zone())
    gone = await stats.member_stats(db, user.gym_id, tz=gym_zone(), activo=False)
    if estado == "inactive":
        rows = await stats.member_stats(db, user.gym_id, tz=gym_zone(), q=q, activo=False)
    else:
        rows = await stats.member_stats(db, user.gym_id, tz=gym_zone(), q=q) if q else everyone
        rows = stats.filter_members(rows, estado or None)
    counts = {k: len(stats.filter_members(everyone, k or None)) for k in STATES}
    counts["inactive"] = len(gone)
    return render(
        request,
        "admin_socios.html",
        user,
        title="Socios",
        active="admin_socios",
        rows=rows,
        total=len(everyone),
        counts=counts,
        states=STATES,
        estado=estado,
        q=q,
    )


@router.post("/socios/{socio_id}/aviso")
async def send_notice(
    request: Request,
    socio_id: uuid.UUID,
    user: AdminUser,
    db: Db,
    csrf_token: Annotated[str, Form()],
    volver: Annotated[Literal["resumen", "socios"], Form()] = "resumen",
) -> Response:
    session.check_csrf(request, csrf_token)
    try:
        await stats.send_notice(db, user.gym_id, user, socio_id)
    except training.NotFound:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No encontrado") from None
    target = "/panel/resumen" if volver == "resumen" else "/panel/admin/socios?estado=away"
    return redirect(target)
