"""Ejercicios, planes, asignaciones y socios.

Toda función recibe el `gym_id` de quien hace la petición y solo ve o toca filas de ese
gimnasio: pedir por id algo de otro gimnasio es lo mismo que pedir algo que no existe.
"""

import uuid
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from sqlalchemy import Select, func, or_, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import utcnow
from app.models.training import Exercise, MuscleGroup, Plan, PlanAssignment, PlanExercise
from app.models.user import Role, User
from app.services import auth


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
    stmt = (
        select(Exercise)
        .where(Exercise.gym_id == gym_id, Exercise.archivado_en.is_(None))
        .order_by(Exercise.nombre)
    )
    if grupo is not None:
        stmt = stmt.where(Exercise.grupo_muscular == grupo)
    if q and q.strip():
        stmt = stmt.where(Exercise.nombre.ilike(f"%{_escape_like(q.strip())}%", escape="\\"))
    return list(await db.scalars(stmt))


async def get_exercise(db: AsyncSession, gym_id: uuid.UUID, exercise_id: uuid.UUID) -> Exercise:
    exercise: Exercise | None = await db.scalar(
        select(Exercise).where(
            Exercise.id == exercise_id,
            Exercise.gym_id == gym_id,
            Exercise.archivado_en.is_(None),
        )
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
    """Saca el ejercicio de la biblioteca (lo archiva). No se puede si está en algún plan.

    Nunca se borra de verdad: un socio puede tener series suyas sin enviar en el teléfono.
    """
    exercise = await get_exercise(db, gym_id, exercise_id)
    message = "Este ejercicio está en algún plan. Quítalo de los planes antes de borrarlo"
    if await _exercise_in_use(db, exercise.id):
        raise Conflict(message)
    # Se repite la condición en el UPDATE: si lo agregaron a un plan justo ahora, no se archiva.
    in_plan = select(PlanExercise.id).where(PlanExercise.exercise_id == exercise.id).exists()
    result = await db.execute(
        update(Exercise)
        .where(Exercise.id == exercise.id, Exercise.archivado_en.is_(None), ~in_plan)
        .values(archivado_en=utcnow())
        .execution_options(synchronize_session=False)
    )
    if result.rowcount == 0:  # type: ignore[attr-defined]
        await db.rollback()
        raise Conflict(message)
    await db.commit()


async def _exercise_in_use(db: AsyncSession, exercise_id: uuid.UUID) -> bool:
    """En algún plan (vigente o archivado con filas)."""
    count = await db.scalar(select(func.count()).where(PlanExercise.exercise_id == exercise_id))
    return bool(count)


# --- Planes ---------------------------------------------------------------------


async def list_plans(db: AsyncSession, gym_id: uuid.UUID) -> list[Plan]:
    stmt = select(Plan).where(Plan.gym_id == gym_id, Plan.archivado_en.is_(None))
    return list(await db.scalars(stmt.order_by(Plan.nombre)))


async def get_plan(db: AsyncSession, gym_id: uuid.UUID, plan_id: uuid.UUID) -> Plan:
    plan: Plan | None = await db.scalar(
        select(Plan).where(Plan.id == plan_id, Plan.gym_id == gym_id, Plan.archivado_en.is_(None))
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
    """Borra el plan. Si algún socio lo tuvo, se archiva para no perder su historial."""
    plan = await get_plan(db, gym_id, plan_id)
    asignaciones = (
        select(func.count()).select_from(PlanAssignment).where(PlanAssignment.plan_id == plan.id)
    )
    if await db.scalar(asignaciones.where(PlanAssignment.hasta.is_(None))):
        raise Conflict("Hay socios con este plan. Cámbiales el plan antes de borrarlo")
    if await db.scalar(asignaciones):
        plan.archivado_en = utcnow()
        # Sus ejercicios ya no hacen falta, y así quedan libres para borrarse de la biblioteca.
        plan.ejercicios.clear()
    else:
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


async def add_plan_exercises(
    db: AsyncSession,
    gym_id: uuid.UUID,
    plan_id: uuid.UUID,
    exercise_ids: list[uuid.UUID],
    *,
    series: int,
    reps: str,
) -> Plan:
    """Agrega varios ejercicios al final del plan: todos o ninguno; los repetidos, una vez."""
    plan = await get_plan(db, gym_id, plan_id)
    exercises = [await get_exercise(db, gym_id, e) for e in dict.fromkeys(exercise_ids)]
    for exercise in exercises:
        plan.ejercicios.append(
            PlanExercise(
                exercise=exercise,
                orden=len(plan.ejercicios) + 1,
                series=series,
                reps=reps,
                peso_objetivo_kg=None,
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
    # Bloquea al socio hasta el commit: dos asignaciones a la vez se ponen en fila.
    await db.execute(select(User.id).where(User.id == socio.id).with_for_update())
    actual = await _current_assignment(db, socio.id)
    if actual is not None:
        if actual.plan_id == plan.id:
            return
        actual.hasta = _today()
        await db.flush()  # cierra la vigente antes de abrir la nueva (índice único parcial)
    db.add(PlanAssignment(socio_id=socio.id, plan_id=plan.id, desde=_today()))
    await _commit_unique(
        db, "El plan de este socio acaba de cambiar. Revísalo y vuelve a intentarlo"
    )


async def unassign_plan(db: AsyncSession, gym_id: uuid.UUID, socio_id: uuid.UUID) -> None:
    socio = await _get_socio(db, gym_id, socio_id)
    actual = await _current_assignment(db, socio.id)
    if actual is not None:
        actual.hasta = _today()
        await db.commit()


async def assignment_history(
    db: AsyncSession, gym_id: uuid.UUID, socio_id: uuid.UUID
) -> list[PlanAssignment]:
    """Asignaciones del socio (de este gimnasio); la vigente va al final."""
    socio = await _get_socio(db, gym_id, socio_id)
    stmt = (
        select(PlanAssignment)
        .where(PlanAssignment.socio_id == socio.id)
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


def _members_query(gym_id: uuid.UUID, *, activo: bool | None = True) -> Select[User, Plan]:
    """Socios del gimnasio con su plan vigente. `activo=None` incluye activos e inactivos."""
    stmt = (
        select(User, Plan)
        .outerjoin(
            PlanAssignment,
            (PlanAssignment.socio_id == User.id) & PlanAssignment.hasta.is_(None),
        )
        .outerjoin(Plan, Plan.id == PlanAssignment.plan_id)
        .where(User.gym_id == gym_id, User.rol == Role.SOCIO)
    )
    return stmt if activo is None else stmt.where(User.activo.is_(activo))


async def list_members(
    db: AsyncSession,
    gym_id: uuid.UUID,
    filtro: str | None = None,
    q: str | None = None,
    *,
    activo: bool | None = True,
) -> list[MemberRow]:
    """Socios del gimnasio (por defecto, solo activos). `filtro="noplan"`: los sin plan."""
    stmt = _members_query(gym_id, activo=activo).order_by(User.nombre)
    if filtro == "noplan":
        stmt = stmt.where(Plan.id.is_(None))
    if q and q.strip():
        pattern = f"%{_escape_like(q.strip())}%"
        stmt = stmt.where(
            or_(User.nombre.ilike(pattern, escape="\\"), User.email.ilike(pattern, escape="\\"))
        )
    return [MemberRow(user, plan) for user, plan in (await db.execute(stmt)).unique().all()]


async def get_member(
    db: AsyncSession, gym_id: uuid.UUID, socio_id: uuid.UUID, *, activo: bool | None = True
) -> MemberRow:
    stmt = _members_query(gym_id, activo=activo).where(User.id == socio_id)
    row = (await db.execute(stmt)).unique().first()
    if row is None:
        raise NotFound
    return MemberRow(row[0], row[1])


async def list_coaches(db: AsyncSession, gym_id: uuid.UUID) -> list[User]:
    """Entrenadores activos del gimnasio, por nombre."""
    stmt = (
        select(User)
        .where(User.gym_id == gym_id, User.rol == Role.ENTRENADOR, User.activo.is_(True))
        .order_by(User.nombre)
    )
    return list(await db.scalars(stmt))


async def set_member_active(
    db: AsyncSession, gym_id: uuid.UUID, socio_id: uuid.UUID, active: bool
) -> None:
    """Da de baja o reactiva a un socio sin borrar nada. Al darlo de baja se cierra su sesión."""
    socio = (await get_member(db, gym_id, socio_id, activo=None)).user
    socio.activo = active
    await db.commit()
    if not active:
        await auth.revoke_all(db, socio.id)


async def set_member_coach(
    db: AsyncSession, gym_id: uuid.UUID, socio_id: uuid.UUID, coach_id: uuid.UUID | None
) -> None:
    """Asigna (o quita, con `None`) el entrenador de un socio. Ambos deben ser del gimnasio."""
    socio = (await get_member(db, gym_id, socio_id, activo=None)).user
    if coach_id is not None and coach_id not in {c.id for c in await list_coaches(db, gym_id)}:
        raise NotFound
    socio.entrenador_id = coach_id
    await db.commit()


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
