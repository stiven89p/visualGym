"""Rutas del socio: su plan para guardar en el teléfono, su semana y la sincronización."""

from typing import Annotated
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.core.deps import Db, require_role
from app.models.user import Role, User
from app.schemas.workouts import MyPlanOut, SyncIn, SyncOut, TodayOut
from app.services import workouts

router = APIRouter(tags=["socio"])

Member = Annotated[User, Depends(require_role(Role.SOCIO))]


@router.get("/me/plan", response_model=MyPlanOut)
async def my_plan(user: Member, db: Db) -> MyPlanOut:
    """Plan vigente con sus ejercicios. La app lo guarda para entrenar sin conexión."""
    return MyPlanOut(plan=await workouts.my_plan(db, user))


@router.get("/me/today", response_model=TodayOut)
async def today(user: Member, db: Db, tz: Annotated[str, Query(max_length=64)] = "UTC") -> TodayOut:
    """Plan de hoy y sesiones de esta semana (de lunes a domingo en la zona horaria `tz`)."""
    try:
        zone = ZoneInfo(tz)
    except (ZoneInfoNotFoundError, ValueError):
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT, "Zona horaria no válida"
        ) from None
    return await workouts.today(db, user, zone)


@router.post("/sync", response_model=SyncOut)
async def sync(batch: SyncIn, user: Member, db: Db) -> SyncOut:
    """Recibe sesiones y series creadas en el teléfono. Reenviar el mismo lote es seguro."""
    return await workouts.sync(db, user, batch)
