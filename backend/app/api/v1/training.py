"""Ejercicios, planes y socios para entrenadores y administradores."""

import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from typing import Annotated
from zoneinfo import ZoneInfo

from fastapi import APIRouter, HTTPException, Query, Response, status

from app.core.config import get_settings
from app.core.deps import Db, Staff
from app.models.training import MuscleGroup, Plan, PlanExercise
from app.models.user import User
from app.schemas.stats import MemberFilter
from app.schemas.training import (
    AssignIn,
    ExerciseIn,
    ExerciseOut,
    MemberDetail,
    MemberOut,
    MemberRef,
    PlanExerciseIn,
    PlanExerciseOut,
    PlanExerciseUpdate,
    PlanIn,
    PlanOut,
    PlanRef,
    PlanSummary,
)
from app.services import stats, training

router = APIRouter()

# Texto de búsqueda (nombre o correo): más largo no tiene sentido y encarece la consulta.
Search = Annotated[str | None, Query(max_length=100)]


@contextmanager
def http_errors() -> Iterator[None]:
    """Traduce los errores de los servicios a respuestas HTTP."""
    try:
        yield
    except training.NotFound:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No encontrado") from None
    except training.Conflict as e:
        raise HTTPException(status.HTTP_409_CONFLICT, str(e)) from None


def _rows(rows: list[PlanExercise]) -> list[PlanExerciseOut]:
    return [
        PlanExerciseOut(
            id=r.id,
            exercise_id=r.exercise_id,
            nombre=r.exercise.nombre,
            grupo_muscular=r.exercise.grupo_muscular,
            orden=r.orden,
            series=r.series,
            reps=r.reps,
            peso_objetivo_kg=r.peso_objetivo_kg,
        )
        for r in rows
    ]


def _refs(users: list[User]) -> list[MemberRef]:
    return [MemberRef(id=u.id, nombre=u.nombre) for u in users]


async def _plan_out(db: Db, plan: Plan) -> PlanOut:
    socios = (await training.members_by_plan(db, plan.gym_id)).get(plan.id, [])
    return PlanOut(
        id=plan.id,
        nombre=plan.nombre,
        sesiones_por_semana=plan.sesiones_por_semana,
        ejercicios=_rows(plan.ejercicios),
        socios=_refs(socios),
    )


# --- Ejercicios -----------------------------------------------------------------


@router.get("/exercises", response_model=list[ExerciseOut], tags=["ejercicios"])
async def list_exercises(
    user: Staff, db: Db, group: MuscleGroup | None = None, q: Search = None
) -> list[ExerciseOut]:
    items = await training.list_exercises(db, user.gym_id, group, q)
    return [ExerciseOut.model_validate(e) for e in items]


@router.post(
    "/exercises",
    response_model=ExerciseOut,
    status_code=status.HTTP_201_CREATED,
    tags=["ejercicios"],
)
async def create_exercise(data: ExerciseIn, user: Staff, db: Db) -> ExerciseOut:
    with http_errors():
        exercise = await training.create_exercise(
            db, user.gym_id, nombre=data.nombre, grupo=data.grupo_muscular, equipo=data.equipo
        )
    return ExerciseOut.model_validate(exercise)


@router.put("/exercises/{exercise_id}", response_model=ExerciseOut, tags=["ejercicios"])
async def update_exercise(
    exercise_id: uuid.UUID, data: ExerciseIn, user: Staff, db: Db
) -> ExerciseOut:
    with http_errors():
        exercise = await training.update_exercise(
            db,
            user.gym_id,
            exercise_id,
            nombre=data.nombre,
            grupo=data.grupo_muscular,
            equipo=data.equipo,
        )
    return ExerciseOut.model_validate(exercise)


@router.delete(
    "/exercises/{exercise_id}", status_code=status.HTTP_204_NO_CONTENT, tags=["ejercicios"]
)
async def delete_exercise(exercise_id: uuid.UUID, user: Staff, db: Db) -> Response:
    with http_errors():
        await training.delete_exercise(db, user.gym_id, exercise_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# --- Planes ---------------------------------------------------------------------


@router.get("/plans", response_model=list[PlanSummary], tags=["planes"])
async def list_plans(user: Staff, db: Db) -> list[PlanSummary]:
    socios = await training.members_by_plan(db, user.gym_id)
    return [
        PlanSummary(
            id=p.id,
            nombre=p.nombre,
            sesiones_por_semana=p.sesiones_por_semana,
            num_ejercicios=len(p.ejercicios),
            socios=_refs(socios.get(p.id, [])),
        )
        for p in await training.list_plans(db, user.gym_id)
    ]


@router.post("/plans", response_model=PlanOut, status_code=status.HTTP_201_CREATED, tags=["planes"])
async def create_plan(data: PlanIn, user: Staff, db: Db) -> PlanOut:
    with http_errors():
        plan = await training.create_plan(
            db,
            user.gym_id,
            creado_por=user.id,
            nombre=data.nombre,
            sesiones_por_semana=data.sesiones_por_semana,
        )
    return await _plan_out(db, plan)


@router.get("/plans/{plan_id}", response_model=PlanOut, tags=["planes"])
async def get_plan(plan_id: uuid.UUID, user: Staff, db: Db) -> PlanOut:
    with http_errors():
        plan = await training.get_plan(db, user.gym_id, plan_id)
    return await _plan_out(db, plan)


@router.put("/plans/{plan_id}", response_model=PlanOut, tags=["planes"])
async def update_plan(plan_id: uuid.UUID, data: PlanIn, user: Staff, db: Db) -> PlanOut:
    with http_errors():
        plan = await training.update_plan(
            db,
            user.gym_id,
            plan_id,
            nombre=data.nombre,
            sesiones_por_semana=data.sesiones_por_semana,
        )
    return await _plan_out(db, plan)


@router.delete("/plans/{plan_id}", status_code=status.HTTP_204_NO_CONTENT, tags=["planes"])
async def delete_plan(plan_id: uuid.UUID, user: Staff, db: Db) -> Response:
    with http_errors():
        await training.delete_plan(db, user.gym_id, plan_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/plans/{plan_id}/exercises",
    response_model=PlanOut,
    status_code=status.HTTP_201_CREATED,
    tags=["planes"],
)
async def add_plan_exercise(
    plan_id: uuid.UUID, data: PlanExerciseIn, user: Staff, db: Db
) -> PlanOut:
    with http_errors():
        plan = await training.add_plan_exercise(
            db,
            user.gym_id,
            plan_id,
            exercise_id=data.exercise_id,
            series=data.series,
            reps=data.reps,
            peso_objetivo_kg=data.peso_objetivo_kg,
        )
    return await _plan_out(db, plan)


@router.put("/plans/{plan_id}/exercises/{row_id}", response_model=PlanOut, tags=["planes"])
async def update_plan_exercise(
    plan_id: uuid.UUID, row_id: uuid.UUID, data: PlanExerciseUpdate, user: Staff, db: Db
) -> PlanOut:
    with http_errors():
        plan = await training.update_plan_exercise(
            db,
            user.gym_id,
            plan_id,
            row_id,
            series=data.series,
            reps=data.reps,
            peso_objetivo_kg=data.peso_objetivo_kg,
        )
    return await _plan_out(db, plan)


@router.delete("/plans/{plan_id}/exercises/{row_id}", response_model=PlanOut, tags=["planes"])
async def remove_plan_exercise(
    plan_id: uuid.UUID, row_id: uuid.UUID, user: Staff, db: Db
) -> PlanOut:
    with http_errors():
        plan = await training.remove_plan_exercise(db, user.gym_id, plan_id, row_id)
    return await _plan_out(db, plan)


@router.post("/plans/{plan_id}/assign", status_code=status.HTTP_204_NO_CONTENT, tags=["planes"])
async def assign_plan(plan_id: uuid.UUID, data: AssignIn, user: Staff, db: Db) -> Response:
    with http_errors():
        await training.assign_plan(db, user.gym_id, plan_id, data.socio_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# --- Socios ---------------------------------------------------------------------


def _plan_ref(plan: Plan | None) -> PlanRef | None:
    return PlanRef(id=plan.id, nombre=plan.nombre) if plan else None


@router.get("/members", response_model=list[MemberOut], tags=["socios"])
async def list_members(
    user: Staff,
    db: Db,
    filter: MemberFilter | None = None,  # noqa: A002  (nombre del parámetro en la URL)
    q: Search = None,
) -> list[MemberOut]:
    """Socios con estado y adherencia. `filter`: low (adherencia < 70 %), noplan, away, active."""
    rows = await stats.member_stats(db, user.gym_id, tz=ZoneInfo(get_settings().timezone), q=q)
    return [_member_out(r) for r in stats.filter_members(rows, filter)]


def _member_out(r: stats.MemberStats) -> MemberOut:
    return MemberOut(
        id=r.user.id,
        nombre=r.user.nombre,
        email=r.user.email,
        plan=_plan_ref(r.plan),
        estado=r.status,
        adherencia=r.adherence,
        ultima_sesion=r.last_session,
        entrenador=r.coach,
    )


@router.get("/members/{socio_id}", response_model=MemberDetail, tags=["socios"])
async def get_member(socio_id: uuid.UUID, user: Staff, db: Db) -> MemberDetail:
    zone = ZoneInfo(get_settings().timezone)
    found = await stats.member_stats(db, user.gym_id, tz=zone, only=socio_id)
    if not found:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No encontrado")
    row = found[0]
    return MemberDetail(
        **_member_out(row).model_dump(),
        ejercicios=_rows(row.plan.ejercicios) if row.plan else [],
    )
