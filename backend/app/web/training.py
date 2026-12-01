"""Pantallas del panel: Mis socios, Planes de entrenamiento y Ejercicios.

Usan los mismos servicios que la API JSON. Cada formulario guarda al momento y redirige
de vuelta a la página; si algo falla, la página muestra el motivo una vez.
"""

import uuid
from decimal import Decimal, InvalidOperation
from typing import Annotated, Literal
from urllib.parse import urlencode
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, Form, HTTPException, Request, Response, status
from pydantic import ValidationError

from app.core.config import get_settings
from app.core.deps import Db
from app.models.training import MuscleGroup
from app.schemas.training import ExerciseIn, PlanExerciseUpdate, PlanIn
from app.services import stats, training
from app.web import session
from app.web.render import redirect, render
from app.web.session import PanelUser

INVALID = "Revisa los datos del formulario."
DEFAULT_SERIES, DEFAULT_REPS = 3, "10"
MAX_SEARCH = 100
MAX_ADD = 50


async def csrf_protect(request: Request, csrf_token: Annotated[str, Form()]) -> None:
    session.check_csrf(request, csrf_token)


router = APIRouter()
Csrf = [Depends(csrf_protect)]


def _url(path: str, **params: object) -> str:
    query = {k: str(v) for k, v in params.items() if v not in (None, "")}
    return f"{path}?{urlencode(query)}" if query else path


def _not_found() -> HTTPException:
    return HTTPException(status.HTTP_404_NOT_FOUND, "No encontrado")


def _parse_peso(text: str) -> Decimal | None:
    """`62,5` o `62.5` → Decimal; vacío → None (peso corporal)."""
    text = text.strip().replace(",", ".")
    if not text:
        return None
    try:
        return Decimal(text)
    except InvalidOperation:
        raise ValueError("peso no válido") from None


# --- Mis socios -----------------------------------------------------------------


@router.get("/socios")
async def members_page(
    request: Request,
    user: PanelUser,
    db: Db,
    filtro: str = "",
    q: str = "",
    sel: uuid.UUID | None = None,
) -> Response:
    filtro = filtro if filtro in ("low", "noplan") else ""
    q = q[:MAX_SEARCH]
    zone = ZoneInfo(get_settings().timezone)
    todos = await stats.member_stats(db, user.gym_id, tz=zone)
    found = await stats.member_stats(db, user.gym_id, tz=zone, q=q) if q else todos
    members = stats.filter_members(found, filtro or None)
    selected = next((m for m in members if m.user.id == sel), members[0] if members else None)
    return render(
        request,
        "socios.html",
        user,
        title="Mis socios",
        active="socios",
        members=members,
        selected=selected,
        plans=await training.list_plans(db, user.gym_id),
        filtro=filtro,
        q=q,
        counts={k: len(stats.filter_members(todos, k or None)) for k in ("", "low", "noplan")},
    )


@router.post("/socios/{socio_id}/plan", dependencies=Csrf)
async def member_set_plan(
    socio_id: uuid.UUID,
    user: PanelUser,
    db: Db,
    plan_id: Annotated[str, Form()] = "",
    volver: Annotated[Literal["lista", "reporte"], Form()] = "lista",
) -> Response:
    """Asigna el plan elegido al socio; sin plan elegido, le quita el que tenga.

    Vuelve a la lista «Mis socios» o al reporte del socio, según desde dónde se envió.
    """
    try:
        if plan_id:
            await training.assign_plan(db, user.gym_id, uuid.UUID(plan_id), socio_id)
        else:
            await training.unassign_plan(db, user.gym_id, socio_id)
    except (training.NotFound, ValueError):
        raise _not_found() from None
    if volver == "reporte":
        return redirect(f"/panel/socios/{socio_id}")
    return redirect(_url("/panel/socios", sel=socio_id))


# --- Planes ---------------------------------------------------------------------


@router.get("/planes")
async def plans_page(
    request: Request, user: PanelUser, db: Db, sel: uuid.UUID | None = None
) -> Response:
    plans = await training.list_plans(db, user.gym_id)
    selected = next((p for p in plans if p.id == sel), plans[0] if plans else None)
    return render(
        request,
        "planes.html",
        user,
        title="Planes de entrenamiento",
        active="planes",
        plans=plans,
        selected=selected,
        members_by_plan=await training.members_by_plan(db, user.gym_id),
        exercises=await training.list_exercises(db, user.gym_id),
    )


@router.post("/planes", dependencies=Csrf)
async def plan_create(
    user: PanelUser,
    db: Db,
    nombre: Annotated[str, Form()] = "",
    sesiones: Annotated[str, Form()] = "",
) -> Response:
    try:
        data = PlanIn.model_validate({"nombre": nombre, "sesiones_por_semana": sesiones})
        plan = await training.create_plan(
            db,
            user.gym_id,
            creado_por=user.id,
            nombre=data.nombre,
            sesiones_por_semana=data.sesiones_por_semana,
        )
    except ValidationError:
        return redirect("/panel/planes", flash=INVALID)
    except training.Conflict as e:
        return redirect("/panel/planes", flash=f"{e}.")
    return redirect(_url("/panel/planes", sel=plan.id))


@router.post("/planes/{plan_id}", dependencies=Csrf)
async def plan_update(
    plan_id: uuid.UUID,
    user: PanelUser,
    db: Db,
    nombre: Annotated[str, Form()] = "",
    sesiones: Annotated[str, Form()] = "",
) -> Response:
    back = _url("/panel/planes", sel=plan_id)
    try:
        data = PlanIn.model_validate({"nombre": nombre, "sesiones_por_semana": sesiones})
        await training.update_plan(
            db,
            user.gym_id,
            plan_id,
            nombre=data.nombre,
            sesiones_por_semana=data.sesiones_por_semana,
        )
    except training.NotFound:
        raise _not_found() from None
    except ValidationError:
        return redirect(back, flash=INVALID)
    except training.Conflict as e:
        return redirect(back, flash=f"{e}.")
    return redirect(back)


@router.post("/planes/{plan_id}/borrar", dependencies=Csrf)
async def plan_delete(plan_id: uuid.UUID, user: PanelUser, db: Db) -> Response:
    try:
        await training.delete_plan(db, user.gym_id, plan_id)
    except training.NotFound:
        raise _not_found() from None
    except training.Conflict as e:
        return redirect(_url("/panel/planes", sel=plan_id), flash=f"{e}.")
    return redirect("/panel/planes")


@router.post("/planes/{plan_id}/ejercicios", dependencies=Csrf)
async def plan_add_exercise(
    plan_id: uuid.UUID,
    user: PanelUser,
    db: Db,
    exercise_id: Annotated[str, Form()] = "",
    series: Annotated[str, Form()] = "",
    reps: Annotated[str, Form()] = "",
    peso: Annotated[str, Form()] = "",
) -> Response:
    back = _url("/panel/planes", sel=plan_id)
    try:
        data = PlanExerciseUpdate.model_validate(
            {"series": series, "reps": reps, "peso_objetivo_kg": _parse_peso(peso)}
        )
        await training.add_plan_exercise(
            db,
            user.gym_id,
            plan_id,
            exercise_id=uuid.UUID(exercise_id),
            series=data.series,
            reps=data.reps,
            peso_objetivo_kg=data.peso_objetivo_kg,
        )
    except training.NotFound:
        raise _not_found() from None
    except ValueError:  # incluye ValidationError y un id o peso mal escritos
        return redirect(back, flash=INVALID)
    return redirect(back)


@router.post("/planes/{plan_id}/ejercicios/{row_id}", dependencies=Csrf)
async def plan_update_exercise(
    plan_id: uuid.UUID,
    row_id: uuid.UUID,
    user: PanelUser,
    db: Db,
    series: Annotated[str, Form()] = "",
    reps: Annotated[str, Form()] = "",
    peso: Annotated[str, Form()] = "",
) -> Response:
    back = _url("/panel/planes", sel=plan_id)
    try:
        data = PlanExerciseUpdate.model_validate(
            {"series": series, "reps": reps, "peso_objetivo_kg": _parse_peso(peso)}
        )
        await training.update_plan_exercise(
            db,
            user.gym_id,
            plan_id,
            row_id,
            series=data.series,
            reps=data.reps,
            peso_objetivo_kg=data.peso_objetivo_kg,
        )
    except training.NotFound:
        raise _not_found() from None
    except ValueError:
        return redirect(back, flash=INVALID)
    return redirect(back)


@router.post("/planes/{plan_id}/ejercicios/{row_id}/quitar", dependencies=Csrf)
async def plan_remove_exercise(
    plan_id: uuid.UUID, row_id: uuid.UUID, user: PanelUser, db: Db
) -> Response:
    try:
        await training.remove_plan_exercise(db, user.gym_id, plan_id, row_id)
    except training.NotFound:
        raise _not_found() from None
    return redirect(_url("/panel/planes", sel=plan_id))


# --- Ejercicios -----------------------------------------------------------------


@router.get("/ejercicios")
async def exercises_page(
    request: Request, user: PanelUser, db: Db, grupo: str = "", q: str = ""
) -> Response:
    group = MuscleGroup(grupo) if grupo in MuscleGroup else None
    q = q[:MAX_SEARCH]
    return render(
        request,
        "ejercicios.html",
        user,
        title="Ejercicios",
        active="ejercicios",
        exercises=await training.list_exercises(db, user.gym_id, group, q),
        groups=[g.value for g in MuscleGroup],
        grupo=group.value if group else "",
        q=q,
        plans=await training.list_plans(db, user.gym_id),
    )


@router.post("/ejercicios", dependencies=Csrf)
async def exercise_create(
    user: PanelUser,
    db: Db,
    nombre: Annotated[str, Form()] = "",
    grupo: Annotated[str, Form()] = "",
    equipo: Annotated[str, Form()] = "",
) -> Response:
    try:
        data = ExerciseIn.model_validate(
            {"nombre": nombre, "grupo_muscular": grupo, "equipo": equipo}
        )
        await training.create_exercise(
            db, user.gym_id, nombre=data.nombre, grupo=data.grupo_muscular, equipo=data.equipo
        )
    except ValidationError:
        return redirect("/panel/ejercicios", flash=INVALID)
    except training.Conflict as e:
        return redirect("/panel/ejercicios", flash=f"{e}.")
    return redirect(_url("/panel/ejercicios", grupo=data.grupo_muscular.value))


@router.post("/ejercicios/agregar", dependencies=Csrf)
async def exercises_add_to_plan(
    user: PanelUser,
    db: Db,
    plan_id: Annotated[str, Form()] = "",
    exercise_ids: Annotated[list[str] | None, Form()] = None,
) -> Response:
    """Agrega al plan los ejercicios marcados, con valores iniciales que luego se ajustan."""
    if not exercise_ids:
        return redirect("/panel/ejercicios", flash="Marca al menos un ejercicio para agregarlo.")
    if len(exercise_ids) > MAX_ADD:
        return redirect(
            "/panel/ejercicios", flash=f"Puedes agregar hasta {MAX_ADD} ejercicios de una vez."
        )
    try:
        plan = uuid.UUID(plan_id)
        ids = [uuid.UUID(e) for e in exercise_ids]
    except ValueError:
        return redirect("/panel/ejercicios", flash="Elige el plan al que quieres agregarlos.")
    try:
        await training.add_plan_exercises(
            db, user.gym_id, plan, ids, series=DEFAULT_SERIES, reps=DEFAULT_REPS
        )
    except training.NotFound:
        raise _not_found() from None
    return redirect(_url("/panel/planes", sel=plan))


@router.post("/ejercicios/{exercise_id}/borrar", dependencies=Csrf)
async def exercise_delete(exercise_id: uuid.UUID, user: PanelUser, db: Db) -> Response:
    try:
        await training.delete_exercise(db, user.gym_id, exercise_id)
    except training.NotFound:
        raise _not_found() from None
    except training.Conflict as e:
        return redirect("/panel/ejercicios", flash=f"{e}.")
    return redirect("/panel/ejercicios")
