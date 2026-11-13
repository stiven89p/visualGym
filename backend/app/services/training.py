"""Ejercicios, planes, asignaciones y socios.

Toda función recibe el `gym_id` de quien hace la petición y solo ve o toca filas de ese
gimnasio: pedir por id algo de otro gimnasio es lo mismo que pedir algo que no existe.
"""

import uuid
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from sqlalchemy import Select, func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import utcnow
from app.models.training import Exercise, MuscleGroup, Plan, PlanAssignment, PlanExercise
from app.models.user import Role, User


class NotFound(Exception):
    pass


class Conflict(Exception):
    """La operación choca con el estado actual; el mensaje se muestra al usuario."""


def _today() -> date:
    return utcnow().date()


# --- Ejercicios -----------------------------------------------------------------


async def list_exercises(
    db: AsyncSession,
    gym_id: uuid.UUID,
    grupo: MuscleGroup | None = None,
    q: str | None = None,
) -> list[Exercise]:
    stmt = select(Exercise).where(Exercise.gym_id == gym_id).order_by(Exercise.nombre)
    if grupo is not None:
        stmt = stmt.where(Exercise.grupo_muscular == grupo)
    if q and q.strip():
        stmt = stmt.where(Exercise.nombre.ilike(f"%{_escape_like(q.strip())}%", escape="\\"))
    return list(await db.scalars(stmt))


async def get_exercise(db: AsyncSession, gym_id: uuid.UUID, exercise_id: uuid.UUID) -> Exercise:
    exercise: Exercise | None = await db.scalar(
        select(Exercise).where(Exercise.id == exercise_id, Exercise.gym_id == gym_id)
    )
    if exercise is None:
        raise NotFound
    return exercise


async def create_exercise(
    db: AsyncSession, gym_id: uuid.UUID, *, nombre: str, grupo: MuscleGroup, equipo: str
) -> Exercise:
    exercise = Exercise(gym_id=gym_id, nombre=nombre, grupo_muscular=grupo, equipo=equipo)
    db.add(exercise)
    await _commit_unique(db, "Ya hay un ejercicio con ese nombre")
    return exercise


async def update_exercise(
    db: AsyncSession,
    gym_id: uuid.UUID,
    exercise_id: uuid.UUID,
    *,
    nombre: str,
    grupo: MuscleGroup,
    equipo: str,
) -> Exercise:
    exercise = await get_exercise(db, gym_id, exercise_id)
    exercise.nombre, exercise.grupo_muscular, exercise.equipo = nombre, grupo, equipo
    await _commit_unique(db, "Ya hay un ejercicio con ese nombre")
    return exercise


async def delete_exercise(db: AsyncSession, gym_id: uuid.UUID, exercise_id: uuid.UUID) -> None:
    exercise = await get_exercise(db, gym_id, exercise_id)
    en_uso = await db.scalar(
        select(func.count())
        .select_from(PlanExercise)
        .where(PlanExercise.exercise_id == exercise.id)
    )
    if en_uso:
        raise Conflict("Este ejercicio está en algún plan. Quítalo de los planes antes de borrarlo")
    await db.delete(exercise)
    await db.commit()


# --- Planes ---------------------------------------------------------------------


async def list_plans(db: AsyncSession, gym_id: uuid.UUID) -> list[Plan]:
    return list(await db.scalars(select(Plan).where(Plan.gym_id == gym_id).order_by(Plan.nombre)))


async def get_plan(db: AsyncSession, gym_id: uuid.UUID, plan_id: uuid.UUID) -> Plan:
    plan: Plan | None = await db.scalar(
        select(Plan).where(Plan.id == plan_id, Plan.gym_id == gym_id)
    )
    if plan is None:
        raise NotFound
    return plan


async def create_plan(
    db: AsyncSession,
    gym_id: uuid.UUID,
    *,
    creado_por: uuid.UUID,
    nombre: str,
    sesiones_por_semana: int,
) -> Plan:
    plan = Plan(
        gym_id=gym_id,
        creado_por=creado_por,
        nombre=nombre,
        sesiones_por_semana=sesiones_por_semana,
        ejercicios=[],
    )
    db.add(plan)
    await _commit_unique(db, "Ya hay un plan con ese nombre")
    return plan


async def update_plan(
    db: AsyncSession,
    gym_id: uuid.UUID,
    plan_id: uuid.UUID,
    *,
    nombre: str,
    sesiones_por_semana: int,
) -> Plan:
    plan = await get_plan(db, gym_id, plan_id)
    plan.nombre, plan.sesiones_por_semana = nombre, sesiones_por_semana
    await _commit_unique(db, "Ya hay un plan con ese nombre")
    return plan


async def delete_plan(db: AsyncSession, gym_id: uuid.UUID, plan_id: uuid.UUID) -> None:
    plan = await get_plan(db, gym_id, plan_id)
    asignados = await db.scalar(
        select(func.count())
        .select_from(PlanAssignment)
        .where(PlanAssignment.plan_id == plan.id, PlanAssignment.hasta.is_(None))
    )
    if asignados:
        raise Conflict("Hay socios con este plan. Cámbiales el plan antes de borrarlo")
    await db.delete(plan)
    await db.commit()


async def add_plan_exercise(
    db: AsyncSession,
    gym_id: uuid.UUID,
    plan_id: uuid.UUID,
    *,
    exercise_id: uuid.UUID,
    series: int,
    reps: str,
    peso_objetivo_kg: Decimal | None,
) -> Plan:
    plan = await get_plan(db, gym_id, plan_id)
    exercise = await get_exercise(db, gym_id, exercise_id)  # tiene que ser del mismo gimnasio
    plan.ejercicios.append(
        PlanExercise(
            exercise=exercise,
            orden=len(plan.ejercicios) + 1,
            series=series,
            reps=reps,
            peso_objetivo_kg=peso_objetivo_kg,
        )
    )
    await db.commit()
    return plan


async def update_plan_exercise(
    db: AsyncSession,
    gym_id: uuid.UUID,
    plan_id: uuid.UUID,
    row_id: uuid.UUID,
    *,
    series: int,
    reps: str,
    peso_objetivo_kg: Decimal | None,
) -> Plan:
    plan = await get_plan(db, gym_id, plan_id)
    row = _row(plan, row_id)
    row.series, row.reps, row.peso_objetivo_kg = series, reps, peso_objetivo_kg
    await db.commit()
    return plan


async def remove_plan_exercise(
    db: AsyncSession, gym_id: uuid.UUID, plan_id: uuid.UUID, row_id: uuid.UUID
) -> Plan:
    plan = await get_plan(db, gym_id, plan_id)
    plan.ejercicios.remove(_row(plan, row_id))
    for orden, row in enumerate(plan.ejercicios, start=1):
        row.orden = orden
    await db.commit()
    return plan


def _row(plan: Plan, row_id: uuid.UUID) -> PlanExercise:
    for row in plan.ejercicios:
        if row.id == row_id:
            return row
    raise NotFound


# --- Asignación -----------------------------------------------------------------


async def assign_plan(
    db: AsyncSession, gym_id: uuid.UUID, plan_id: uuid.UUID, socio_id: uuid.UUID
) -> None:
    """Asigna el plan al socio. Si ya tenía otro, ese queda cerrado en el historial."""
    plan = await get_plan(db, gym_id, plan_id)
    socio = await _get_socio(db, gym_id, socio_id)
    actual = await _current_assignment(db, socio.id)
    if actual is not None:
        if actual.plan_id == plan.id:
            return
        actual.hasta = _today()
    db.add(PlanAssignment(socio_id=socio.id, plan_id=plan.id, desde=_today()))
    await db.commit()


async def unassign_plan(db: AsyncSession, gym_id: uuid.UUID, socio_id: uuid.UUID) -> None:
    socio = await _get_socio(db, gym_id, socio_id)
    actual = await _current_assignment(db, socio.id)
    if actual is not None:
        actual.hasta = _today()
        await db.commit()


async def assignment_history(db: AsyncSession, socio_id: uuid.UUID) -> list[PlanAssignment]:
    """Asignaciones del socio; la vigente va al final."""
    stmt = (
        select(PlanAssignment)
        .where(PlanAssignment.socio_id == socio_id)
        .order_by(PlanAssignment.hasta.is_(None), PlanAssignment.desde)
    )
    return list(await db.scalars(stmt))


async def members_by_plan(db: AsyncSession, gym_id: uuid.UUID) -> dict[uuid.UUID, list[User]]:
    """Socios que tienen vigente cada plan del gimnasio."""
    stmt = (
        select(PlanAssignment.plan_id, User)
        .join(User, User.id == PlanAssignment.socio_id)
        .where(User.gym_id == gym_id, User.activo, PlanAssignment.hasta.is_(None))
        .order_by(User.nombre)
    )
    result: dict[uuid.UUID, list[User]] = {}
    for plan_id, user in (await db.execute(stmt)).unique().all():
        result.setdefault(plan_id, []).append(user)
    return result


async def _current_assignment(db: AsyncSession, socio_id: uuid.UUID) -> PlanAssignment | None:
    assignment: PlanAssignment | None = await db.scalar(
        select(PlanAssignment).where(
            PlanAssignment.socio_id == socio_id, PlanAssignment.hasta.is_(None)
        )
    )
    return assignment


# --- Socios ---------------------------------------------------------------------


@dataclass
class MemberRow:
    user: User
    plan: Plan | None  # plan vigente


def _members_query(gym_id: uuid.UUID) -> Select[User, Plan]:
    return (
        select(User, Plan)
        .outerjoin(
            PlanAssignment,
            (PlanAssignment.socio_id == User.id) & PlanAssignment.hasta.is_(None),
        )
        .outerjoin(Plan, Plan.id == PlanAssignment.plan_id)
        .where(User.gym_id == gym_id, User.rol == Role.SOCIO, User.activo)
    )


async def list_members(
    db: AsyncSession,
    gym_id: uuid.UUID,
    filtro: str | None = None,
    q: str | None = None,
) -> list[MemberRow]:
    """Socios activos del gimnasio. `filtro="noplan"` deja solo los que no tienen plan."""
    stmt = _members_query(gym_id).order_by(User.nombre)
    if filtro == "noplan":
        stmt = stmt.where(Plan.id.is_(None))
    if q and q.strip():
        pattern = f"%{_escape_like(q.strip())}%"
        stmt = stmt.where(
            or_(User.nombre.ilike(pattern, escape="\\"), User.email.ilike(pattern, escape="\\"))
        )
    return [MemberRow(user, plan) for user, plan in (await db.execute(stmt)).unique().all()]


async def get_member(db: AsyncSession, gym_id: uuid.UUID, socio_id: uuid.UUID) -> MemberRow:
    row = (await db.execute(_members_query(gym_id).where(User.id == socio_id))).unique().first()
    if row is None:
        raise NotFound
    return MemberRow(row[0], row[1])


async def _get_socio(db: AsyncSession, gym_id: uuid.UUID, socio_id: uuid.UUID) -> User:
    return (await get_member(db, gym_id, socio_id)).user


# --- Utilidades -----------------------------------------------------------------


def _escape_like(text: str) -> str:
    return text.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


async def _commit_unique(db: AsyncSession, message: str) -> None:
    try:
        await db.commit()
    except IntegrityError:
        await db.rollback()
        raise Conflict(message) from None
