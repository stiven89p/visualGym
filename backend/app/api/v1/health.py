from typing import Annotated

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.db.session import get_db

router = APIRouter(tags=["salud"])


class Health(BaseModel):
    status: str
    database: str
    # Nodo y zona que respondieron (GV_INSTANCE_ID y GV_AZ); null fuera de AWS.
    instancia: str | None = None
    zona: str | None = None


@router.get("/health", response_model=Health)
async def health(db: Annotated[AsyncSession, Depends(get_db)]) -> Health:
    try:
        await db.execute(text("SELECT 1"))
        database = "ok"
    except Exception:
        database = "error"
    settings = get_settings()
    return Health(status="ok", database=database, instancia=settings.instance_id, zona=settings.az)
