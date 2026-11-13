from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, Depends, Form, Request, Response, status
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates

from app.core.deps import Db
from app.models.user import User
from app.services import auth
from app.web import session
from app.web.session import PanelUser

WEB_DIR = Path(__file__).parent
templates = Jinja2Templates(directory=WEB_DIR / "templates")

panel_router = APIRouter(include_in_schema=False)

ROLE_LABELS = {"entrenador": "Entrenador", "admin": "Administrador"}


def _login_page(request: Request, *, error: str | None = None, email: str = "") -> HTMLResponse:
    token = session.csrf_token(request)
    response = templates.TemplateResponse(
        request,
        "login.html",
        {"title": "Entrar", "csrf_token": token, "error": error, "email": email},
        status_code=status.HTTP_400_BAD_REQUEST if error else status.HTTP_200_OK,
    )
    session.set_csrf_cookie(response, token)
    return response


@panel_router.get("/login", response_class=HTMLResponse)
async def login_form(
    request: Request, user: Annotated[User | None, Depends(session.get_panel_user_or_none)]
) -> Response:
    if user is not None:
        return RedirectResponse("/panel/", status.HTTP_303_SEE_OTHER)
    return _login_page(request)


@panel_router.post("/login", response_class=HTMLResponse)
async def login_submit(
    request: Request,
    db: Db,
    email: Annotated[str, Form(max_length=254)],
    password: Annotated[str, Form(max_length=128)],
    csrf_token: Annotated[str, Form()],
) -> Response:
    session.check_csrf(request, csrf_token)
    user = await auth.authenticate(db, email, password)
    if user is None:
        return _login_page(request, error="Correo o contraseña incorrectos.", email=email)
    if user.rol not in session.PANEL_ROLES:
        return _login_page(
            request,
            error="El panel es para entrenadores y administradores. Los socios usan la app.",
            email=email,
        )
    response = RedirectResponse("/panel/", status.HTTP_303_SEE_OTHER)
    session.start_session(response, user)
    return response


@panel_router.post("/logout")
async def logout(request: Request, csrf_token: Annotated[str, Form()]) -> Response:
    session.check_csrf(request, csrf_token)
    response = RedirectResponse(session.LOGIN_PATH, status.HTTP_303_SEE_OTHER)
    session.end_session(response)
    return response


@panel_router.get("/", response_class=HTMLResponse)
async def index(request: Request, user: PanelUser) -> Response:
    token = session.csrf_token(request)
    response = templates.TemplateResponse(
        request,
        "index.html",
        {
            "title": "Inicio",
            "user": user,
            "gym": user.gym,
            "role_label": ROLE_LABELS[user.rol.value],
            "csrf_token": token,
        },
    )
    session.set_csrf_cookie(response, token)
    return response
