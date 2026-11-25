"""Accesibilidad del panel: salto al contenido, gráfico con texto y acento legible."""

from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Gym, Role
from app.web.render import PANEL_TEXT, accent_text
from tests.conftest import make_user
from tests.test_panel import panel_login


async def test_pages_have_skip_link_and_main_landmark(
    client: AsyncClient, db: AsyncSession, gym: Gym
) -> None:
    login_page = (await client.get("/panel/login")).text
    assert '<html lang="es">' in login_page and 'id="contenido"' in login_page

    await make_user(db, gym, Role.ADMIN, "admin.demo@example.com")
    assert await panel_login(client, "admin.demo@example.com") == 303
    for path in ("/panel/resumen", "/panel/admin/socios", "/panel/socios", "/panel/marca"):
        page = (await client.get(path)).text
        assert '<a class="skip-link" href="#contenido">Saltar al contenido</a>' in page
        assert '<main class="main" id="contenido" tabindex="-1">' in page
        assert '<nav class="side" aria-label="Panel">' in page
        assert 'aria-current="page"' in page


async def test_attendance_chart_has_text_for_screen_readers(
    client: AsyncClient, db: AsyncSession, gym: Gym
) -> None:
    await make_user(db, gym, Role.ADMIN, "admin.demo@example.com")
    assert await panel_login(client, "admin.demo@example.com") == 303
    page = (await client.get("/panel/resumen")).text
    assert 'aria-label="Socios que entrenaron cada día, últimos 7 días"' in page
    assert page.count('<span class="sr-only">') >= 7
    assert "Hoy, " in page and ": 0 socios</span>" in page


def test_accent_text_falls_back_when_the_color_is_hard_to_read() -> None:
    assert accent_text("#C6F24E") == "#C6F24E"
    assert accent_text("#1A2B8F") == PANEL_TEXT  # azul oscuro sobre fondo oscuro
    assert accent_text("no-es-un-color") == "#C6F24E"


async def test_layout_sets_the_readable_accent(
    client: AsyncClient, db: AsyncSession, gym: Gym
) -> None:
    gym.color_acento = "#1A2B8F"
    await db.commit()
    await make_user(db, gym, Role.ENTRENADOR, "entrenador.demo@example.com")
    assert await panel_login(client, "entrenador.demo@example.com") == 303
    page = (await client.get("/panel/socios")).text
    assert f"--accent-text: {PANEL_TEXT}" in page
