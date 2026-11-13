"""Plantillas del panel y utilidades comunes a todas sus páginas."""

import re
from decimal import Decimal
from pathlib import Path
from typing import Any
from urllib.parse import quote, unquote

from fastapi import Request, Response, status
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates

from app.core.config import get_settings
from app.models.gym import DEFAULT_ACCENT
from app.models.user import User
from app.web import session

WEB_DIR = Path(__file__).parent
templates = Jinja2Templates(directory=WEB_DIR / "templates")

ROLE_LABELS = {"entrenador": "Entrenador", "admin": "Administrador"}
FLASH_COOKIE = "gv_flash"
_HEX_COLOR = re.compile(r"#[0-9A-Fa-f]{6}")


def accent(color: str | None) -> str:
    """Color del gimnasio listo para usar en CSS; si no es `#RRGGBB`, el color por defecto."""
    return color if color and _HEX_COLOR.fullmatch(color) else DEFAULT_ACCENT


def peso(kg: Decimal | None) -> str:
    """`62,5 kg`, o `Peso corporal` si no hay peso objetivo."""
    if kg is None:
        return "Peso corporal"
    return f"{format(kg.normalize(), 'f').replace('.', ',')} kg"


def peso_input(kg: Decimal | None) -> str:
    return "" if kg is None else format(kg.normalize(), "f").replace(".", ",")


def plural(n: int, singular: str, plural_form: str) -> str:
    return f"{n} {singular if n == 1 else plural_form}"


templates.env.filters["accent"] = accent
templates.env.filters["peso"] = peso
templates.env.filters["peso_input"] = peso_input
templates.env.globals["plural"] = plural


def render(
    request: Request, template: str, user: User, *, title: str, active: str, **context: Any
) -> HTMLResponse:
    """Página del panel con el menú lateral, el token CSRF y el aviso pendiente (si lo hay)."""
    token = session.csrf_token(request)
    flash = request.cookies.get(FLASH_COOKIE)
    response = templates.TemplateResponse(
        request,
        template,
        {
            "title": title,
            "active": active,
            "user": user,
            "gym": user.gym,
            "role_label": ROLE_LABELS[user.rol.value],
            "csrf_token": token,
            "flash": unquote(flash) if flash else None,
            **context,
        },
    )
    session.set_csrf_cookie(response, token)
    if flash:
        response.delete_cookie(FLASH_COOKIE, path="/panel")
    return response


def redirect(url: str, *, flash: str | None = None) -> Response:
    """Redirige tras un formulario. `flash` es un aviso que la siguiente página muestra una vez."""
    response = RedirectResponse(url, status.HTTP_303_SEE_OTHER)
    if flash:
        response.set_cookie(
            FLASH_COOKIE,
            quote(flash),
            max_age=60,
            httponly=True,
            samesite="lax",
            secure=get_settings().is_production,
            path="/panel",
        )
    return response
