import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Annotated, Any

from pydantic import AwareDatetime, BaseModel, Field

from app.models.training import MuscleGroup

MAX_SESSIONS = 100
MAX_SETS = 1000


# --- GET /me/plan -----------------------------------------------------------------


class LastSet(BaseModel):
    peso_kg: Decimal | None
    reps: int


class MyPlanExercise(BaseModel):
    id: uuid.UUID  # fila del plan
    exercise_id: uuid.UUID
    nombre: str
    grupo_muscular: MuscleGroup
    equipo: str
    orden: int
    series: int
    reps: str
    peso_objetivo_kg: Decimal | None
    ultima: LastSet | None  # última serie que registró de este ejercicio


class MyPlan(BaseModel):
    id: uuid.UUID
    nombre: str
    sesiones_por_semana: int
    ejercicios: list[MyPlanExercise]


class MyPlanOut(BaseModel):
    plan: MyPlan | None


# --- GET /me/today ----------------------------------------------------------------


class TodayPlan(BaseModel):
    id: uuid.UUID
    nombre: str
    sesiones_por_semana: int
    num_ejercicios: int


class Week(BaseModel):
    inicio: date  # lunes, en la zona horaria pedida
    dias_con_sesion: list[date]
    hechas: int
    objetivo: int


class TodayOut(BaseModel):
    plan: TodayPlan | None
    semana: Week
    ultima_sesion: datetime | None


# --- POST /sync -------------------------------------------------------------------


class SessionIn(BaseModel):
    id: uuid.UUID
    plan_id: uuid.UUID | None = None
    iniciada_en: AwareDatetime
    terminada_en: AwareDatetime | None = None


class SetIn(BaseModel):
    id: uuid.UUID
    session_id: uuid.UUID
    exercise_id: uuid.UUID
    n_serie: Annotated[int, Field(ge=1, le=50)]
    peso_kg: Annotated[Decimal, Field(ge=0, le=999, decimal_places=2)] | None = None
    reps: Annotated[int, Field(ge=0, le=3600)]
    hecha_en: AwareDatetime


class SyncIn(BaseModel):
    """Lote del teléfono. Cada elemento se valida por separado (ver `services.workouts.sync`):
    uno mal formado se devuelve en `rechazadas` sin hacer fallar el resto del lote."""

    sesiones: Annotated[list[dict[str, Any]], Field(max_length=MAX_SESSIONS)] = []
    series: Annotated[list[dict[str, Any]], Field(max_length=MAX_SETS)] = []


class Rejected(BaseModel):
    id: uuid.UUID
    motivo: str


class SyncOut(BaseModel):
    """Ids que el servidor ya tiene guardados; la app los marca como sincronizados."""

    sesiones: list[uuid.UUID]
    series: list[uuid.UUID]
    # No se guardaron y reenviarlos no cambiará nada: la app deja de intentarlo.
    rechazadas: list[Rejected]
