"""Plantillas del panel y utilidades comunes a todas sus páginas."""

import re
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any
from urllib.parse import quote, unquote
from zoneinfo import ZoneInfo

from fastapi import Request, Response, status
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates

from app.core.config import get_settings
from app.core.security import as_utc, utcnow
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


APP_BG = "#0C0E11"  # fondo de la app y texto oscuro sobre el acento
LIGHT_TEXT = "#FFFFFF"
MIN_ACCENT_CONTRAST = 3.0  # mínimo para botones e iconos (WCAG 1.4.11)


def _luminance(color: str) -> float:
    """Luminancia relativa de un `#RRGGBB` (WCAG 2)."""
    channels = []
    for i in (1, 3, 5):
        c = int(color[i : i + 2], 16) / 255
        channels.append(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4)
    r, g, b = channels
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast(a: str, b: str) -> float:
    la, lb = sorted((_luminance(accent(a)), _luminance(accent(b))), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def on_accent(color: str | None) -> str:
    """Texto legible sobre el acento: oscuro como el fondo de la app, o blanco."""
    c = accent(color)
    return APP_BG if contrast(c, APP_BG) >= contrast(c, LIGHT_TEXT) else LIGHT_TEXT


PANEL_SURFACE = "#1C2026"  # fondo más claro del panel donde aparece texto en el color del acento
PANEL_TEXT = "#F3F5F7"
MIN_TEXT_CONTRAST = 4.5  # texto normal (WCAG 1.4.3, nivel AA)


def accent_text(color: str | None) -> str:
    """Acento para texto, iconos y el anillo de foco sobre los fondos oscuros del panel.

    Si el gimnasio eligió un color que apenas se ve sobre el fondo, se usa el texto claro.
    """
    c = accent(color)
    return c if contrast(c, PANEL_SURFACE) >= MIN_TEXT_CONTRAST else PANEL_TEXT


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
templates.env.filters["on_accent"] = on_accent
templates.env.filters["accent_text"] = accent_text
templates.env.filters["peso"] = peso
templates.env.filters["peso_input"] = peso_input
templates.env.globals["plural"] = plural

DAYS = ["lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo"]
MONTHS = [
    "enero",
    "febrero",
    "marzo",
    "abril",
    "mayo",
    "junio",
    "julio",
    "agosto",
    "septiembre",
    "octubre",
    "noviembre",
    "diciembre",
]


def _zone() -> ZoneInfo:
    return ZoneInfo(get_settings().timezone)


def today_text() -> str:
    """«Jueves 12 de noviembre» en la zona del gimnasio."""
    d = utcnow().astimezone(_zone()).date()
    return f"{DAYS[d.weekday()].capitalize()} {d.day} de {MONTHS[d.month - 1]}"


def day_name(d: date) -> str:
    return DAYS[d.weekday()]


def day_short(d: date) -> str:
    return DAYS[d.weekday()][:3].capitalize()


def ultima(moment: datetime | None) -> str:
    """Última sesión en palabras: «hoy», «ayer», «hace 3 días» o «sin registro»."""
    if moment is None:
        return "sin registro"
    days = (utcnow().astimezone(_zone()).date() - as_utc(moment).astimezone(_zone()).date()).days
    return "hoy" if days <= 0 else "ayer" if days == 1 else f"hace {days} días"


templates.env.globals.update(
    today_text=today_text, day_name=day_name, day_short=day_short, ultima=ultima
)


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
