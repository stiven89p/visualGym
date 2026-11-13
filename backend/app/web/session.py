"""Sesión del panel: cookie HttpOnly con un JWT, más protección CSRF de doble envío."""

import secrets
from typing import Annotated

from fastapi import Depends, HTTPException, Request, Response, status

from app.core.config import get_settings
from app.core.deps import Db
from app.core.security import PANEL_SESSION_TTL, create_token, decode_token
from app.models.user import Role, User

SESSION_COOKIE = "gv_session"
CSRF_COOKIE = "gv_csrf"
PANEL_ROLES = (Role.ENTRENADOR, Role.ADMIN)
LOGIN_PATH = "/panel/login"


def start_session(response: Response, user: User) -> None:
    response.set_cookie(
        SESSION_COOKIE,
        create_token(user.id, "panel", PANEL_SESSION_TTL),
        max_age=int(PANEL_SESSION_TTL.total_seconds()),
        httponly=True,
        samesite="lax",
        secure=get_settings().is_production,
        path="/panel",
    )


def end_session(response: Response) -> None:
    response.delete_cookie(SESSION_COOKIE, path="/panel")


def csrf_token(request: Request) -> str:
    """Token de la cookie CSRF, o uno nuevo si aún no hay (se guarda con set_csrf_cookie)."""
    return request.cookies.get(CSRF_COOKIE) or secrets.token_urlsafe(32)


def set_csrf_cookie(response: Response, token: str) -> None:
    response.set_cookie(
        CSRF_COOKIE,
        token,
        httponly=True,
        samesite="lax",
        secure=get_settings().is_production,
        path="/panel",
    )


def check_csrf(request: Request, form_token: str) -> None:
    cookie = request.cookies.get(CSRF_COOKIE)
    if not cookie or not secrets.compare_digest(cookie, form_token):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Formulario caducado, recarga la página")


async def get_panel_user_or_none(request: Request, db: Db) -> User | None:
    token = request.cookies.get(SESSION_COOKIE)
    user_id = decode_token(token, "panel") if token else None
    user = await db.get(User, user_id) if user_id else None
    if user is None or not user.activo or user.rol not in PANEL_ROLES:
        return None
    return user


async def get_panel_user(
    user: Annotated[User | None, Depends(get_panel_user_or_none)],
) -> User:
    if user is None:
        raise HTTPException(status.HTTP_303_SEE_OTHER, headers={"Location": LOGIN_PATH})
    return user


PanelUser = Annotated[User, Depends(get_panel_user)]
