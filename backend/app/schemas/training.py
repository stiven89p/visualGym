import uuid
from datetime import datetime
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from app.models.training import MuscleGroup

Text120 = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
Text60 = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=60)]
Reps = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=20)]
Series = Annotated[int, Field(ge=1, le=20)]
SessionsPerWeek = Annotated[int, Field(ge=1, le=7)]
Weight = Annotated[Decimal, Field(ge=0, le=999, decimal_places=2)]


class ExerciseIn(BaseModel):
    nombre: Text120
    grupo_muscular: MuscleGroup
    equipo: Text60


class ExerciseOut(ExerciseIn):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID


class PlanIn(BaseModel):
    nombre: Text120
    sesiones_por_semana: SessionsPerWeek


class PlanExerciseUpdate(BaseModel):
    series: Series
    reps: Reps
    peso_objetivo_kg: Weight | None = None  # nulo = peso corporal


class PlanExerciseIn(PlanExerciseUpdate):
    exercise_id: uuid.UUID


class PlanExerciseOut(BaseModel):
    id: uuid.UUID
    exercise_id: uuid.UUID
    nombre: str
    grupo_muscular: MuscleGroup
    orden: int
    series: int
    reps: str
    peso_objetivo_kg: Decimal | None


class MemberRef(BaseModel):
    id: uuid.UUID
    nombre: str


class PlanRef(BaseModel):
    id: uuid.UUID
    nombre: str


class PlanSummary(PlanRef):
    sesiones_por_semana: int
    num_ejercicios: int
    socios: list[MemberRef]


class PlanOut(PlanRef):
    sesiones_por_semana: int
    ejercicios: list[PlanExerciseOut]
    socios: list[MemberRef]


class AssignIn(BaseModel):
    socio_id: uuid.UUID


class MemberOut(BaseModel):
    id: uuid.UUID
    nombre: str
    email: str
    plan: PlanRef | None
    estado: Literal["active", "away", "noplan"]
    adherencia: int | None
    ultima_sesion: datetime | None
    entrenador: str | None


class MemberDetail(MemberOut):
    ejercicios: list[PlanExerciseOut]
