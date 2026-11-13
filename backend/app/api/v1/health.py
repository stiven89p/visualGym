from typing import Annotated

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db

router = APIRouter(tags=["salud"])


class Health(BaseModel):
    status: str
    database: str


@router.get("/health", response_model=Health)
async def health(db: Annotated[AsyncSession, Depends(get_db)]) -> Health:
    try:
        await db.execute(text("SELECT 1"))
        database = "ok"
    except Exception:
        database = "error"
    return Health(status="ok", database=database)
