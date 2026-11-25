"""Pantalla «Marca de la app» del administrador: nombre, logo y color que ven los socios."""

from typing import Annotated

from fastapi import APIRouter, File, Form, Request, Response, UploadFile

from app.core.deps import Db
from app.services import gyms
from app.web.render import (
    APP_BG,
    LIGHT_TEXT,
    MIN_ACCENT_CONTRAST,
    accent,
    contrast,
    redirect,
    render,
)
from app.web.stats import AdminUser
from app.web.training import Csrf

router = APIRouter()

SWATCHES = [
    ("Lima", "#C6F24E"),
    ("Celeste", "#5CC8FF"),
    ("Naranja", "#FFB347"),
    ("Coral", "#FF8A7A"),
]


def initials(nombre: str) -> str:
    """«Gimnasio Universitario» → «GU»: lo que se ve cuando no hay logo."""
    return "".join(w[0] for w in nombre.split()[:2]).upper() or "G"


@router.get("/marca")
async def branding_page(request: Request, user: AdminUser) -> Response:
    color = accent(user.gym.color_acento)
    return render(
        request,
        "marca.html",
        user,
        title="Marca de la app",
        active="marca",
        color=color,
        swatches=SWATCHES,
        initials=initials(user.gym.nombre),
        low_contrast=contrast(color, APP_BG) < MIN_ACCENT_CONTRAST,
        min_contrast=MIN_ACCENT_CONTRAST,
        app_bg=APP_BG,
        light_text=LIGHT_TEXT,
        max_logo_mb=gyms.MAX_LOGO_BYTES // (1024 * 1024),
    )


@router.post("/marca", dependencies=Csrf)
async def save_branding(
    user: AdminUser,
    db: Db,
    nombre: Annotated[str, Form(max_length=500)] = "",
    color_acento: Annotated[str, Form(max_length=20)] = "",
    logo: Annotated[UploadFile | None, File()] = None,
    quitar_logo: Annotated[bool, Form()] = False,
) -> Response:
    data = await logo.read(gyms.MAX_LOGO_BYTES + 1) if logo is not None else b""
    try:
        await gyms.update_branding(
            db,
            user.gym_id,
            nombre=nombre,
            color_acento=color_acento,
            logo=data or None,
            quitar_logo=quitar_logo,
        )
    except gyms.BrandingError as e:
        return redirect("/panel/marca", flash=f"{e}.")
    return redirect("/panel/marca", flash="Marca guardada.")
