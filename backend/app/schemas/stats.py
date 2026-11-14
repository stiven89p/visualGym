import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel


class DayOut(BaseModel):
    dia: date
    socios: int


class AwayMember(BaseModel):
    id: uuid.UUID
    nombre: str
    dias_sin_asistir: int | None  # None si nunca ha entrenado
    entrenador: str | None
    aviso_reciente: bool


class OverviewOut(BaseModel):
    socios: int
    activos: int
    hoy: int
    adherencia: int | None
    dias: list[DayOut]
    sin_asistir: list[AwayMember]


class NoticeOut(BaseModel):
    id: uuid.UUID
    socio_id: uuid.UUID
    tipo: str
    creado_en: datetime


class WeekCount(BaseModel):
    inicio: date
    sesiones: int


class WeekBestOut(BaseModel):
    inicio: date
    mejor_kg: Decimal | None


class ExerciseProgressOut(BaseModel):
    exercise_id: uuid.UUID
    nombre: str
    semanas: list[WeekBestOut]
    mejor_kg: Decimal | None
    ganancia_kg: Decimal | None


class ProgressOut(BaseModel):
    sesiones_mes: int
    objetivo_mes: int
    adherencia: int | None
    objetivo_semana: int
    semanas: list[WeekCount]
    ejercicios: list[ExerciseProgressOut]


MemberFilter = Literal["low", "noplan", "away", "active"]
