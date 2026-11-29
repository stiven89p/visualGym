"""Marca del gimnasio: `GET /gym/branding` y la pantalla «Marca de la app» del panel."""

from collections.abc import Iterator
from pathlib import Path
from typing import Any

import boto3
import pytest
from httpx import AsyncClient
from moto import mock_aws
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.models import Gym, Role
from app.services import gyms
from app.web.render import on_accent
from app.web.session import CSRF_COOKIE
from tests.conftest import login, make_user
from tests.test_panel import panel_login

PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64
OTHER_PNG = b"\x89PNG\r\n\x1a\n" + b"\x01" * 64
JPEG = b"\xff\xd8\xff\xe0" + b"\x00" * 64


@pytest.fixture
def media(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Path]:
    """Carpeta de archivos subidos propia de cada test (los ajustes están en caché)."""
    monkeypatch.setattr(get_settings(), "media_dir", tmp_path)
    yield tmp_path


@pytest.fixture
async def admin_panel(client: AsyncClient, db: AsyncSession, gym: Gym) -> AsyncClient:
    await make_user(db, gym, Role.ADMIN, "admin.demo@example.com")
    assert await panel_login(client, "admin.demo@example.com") == 303
    return client


async def save(
    client: AsyncClient,
    *,
    nombre: str = "Gimnasio Demo",
    color: str = "#C6F24E",
    logo: bytes | None = None,
    quitar: bool = False,
    csrf: str | None = None,
) -> str:
    """Envía el formulario y devuelve el aviso que muestra la página siguiente."""
    data = {
        "csrf_token": client.cookies[CSRF_COOKIE] if csrf is None else csrf,
        "nombre": nombre,
        "color_acento": color,
    }
    if quitar:
        data["quitar_logo"] = "true"
    files = {"logo": ("logo.png", logo or b"", "image/png")}
    r = await client.post("/panel/marca", data=data, files=files)
    assert r.status_code == 303, r.text
    assert r.headers["location"] == "/panel/marca"
    page = await client.get("/panel/marca")
    assert page.status_code == 200
    start = page.text.find('class="alert" role="alert">')
    return page.text[start:].split(">", 1)[1].split("<", 1)[0] if start >= 0 else ""


# --- API ------------------------------------------------------------------------


async def test_branding_for_member_and_admin_is_their_own_gym(
    client: AsyncClient, db: AsyncSession, gym: Gym, other_gym: Gym
) -> None:
    other_gym.color_acento = "#5CC8FF"
    await db.commit()
    await make_user(db, gym, Role.SOCIO, "socio.demo@example.com")
    await make_user(db, other_gym, Role.ADMIN, "admin.titan@example.com")

    r = await client.get(
        "/api/v1/gym/branding", headers=await login(client, "socio.demo@example.com")
    )
    assert r.status_code == 200
    assert r.json() == {"nombre": "Gimnasio Demo", "logo_url": None, "color_acento": "#C6F24E"}

    r = await client.get(
        "/api/v1/gym/branding", headers=await login(client, "admin.titan@example.com")
    )
    assert r.json() == {"nombre": "Titan Fitness", "logo_url": None, "color_acento": "#5CC8FF"}


async def test_branding_requires_login(client: AsyncClient, gym: Gym) -> None:
    assert (await client.get("/api/v1/gym/branding")).status_code == 401


# --- Panel ----------------------------------------------------------------------


async def test_admin_sees_branding_page(admin_panel: AsyncClient, media: Path) -> None:
    r = await admin_panel.get("/panel/marca")
    assert r.status_code == 200
    assert "Marca de la app" in r.text
    assert "DEMO01" in r.text
    assert 'href="/panel/marca"' in r.text


async def test_trainer_cannot_open_branding(
    client: AsyncClient, db: AsyncSession, gym: Gym, media: Path
) -> None:
    await make_user(db, gym, Role.ENTRENADOR, "entrenador.demo@example.com")
    assert await panel_login(client, "entrenador.demo@example.com") == 303
    assert (await client.get("/panel/marca")).status_code == 403
    r = await client.post(
        "/panel/marca",
        data={"csrf_token": client.cookies[CSRF_COOKIE], "nombre": "X", "color_acento": "#000000"},
    )
    assert r.status_code == 403
    page = await client.get("/panel/socios")
    assert 'href="/panel/marca"' not in page.text


async def test_save_name_and_color(
    admin_panel: AsyncClient, db: AsyncSession, gym: Gym, media: Path
) -> None:
    assert await save(admin_panel, nombre="  Gimnasio Central  ", color="#5ccbff") == (
        "Marca guardada."
    )
    await db.refresh(gym)
    assert gym.nombre == "Gimnasio Central"
    assert gym.color_acento == "#5CCBFF"


@pytest.mark.parametrize("color", ["5CC8FF", "#5CC8F", "#5CC8FFAA", "#GGGGGG", "rojo", ""])
async def test_invalid_color_is_rejected(
    admin_panel: AsyncClient, db: AsyncSession, gym: Gym, media: Path, color: str
) -> None:
    assert await save(admin_panel, nombre="Otro nombre", color=color) == (
        "El color debe tener el formato #RRGGBB."
    )
    await db.refresh(gym)
    assert (gym.nombre, gym.color_acento) == ("Gimnasio Demo", "#C6F24E")


async def test_empty_or_long_name_is_rejected(
    admin_panel: AsyncClient, db: AsyncSession, gym: Gym, media: Path
) -> None:
    for nombre in ("   ", "x" * 121):
        assert "nombre" in await save(admin_panel, nombre=nombre)
    await db.refresh(gym)
    assert gym.nombre == "Gimnasio Demo"


async def test_save_requires_csrf(
    admin_panel: AsyncClient, db: AsyncSession, gym: Gym, media: Path
) -> None:
    r = await admin_panel.post(
        "/panel/marca",
        data={"csrf_token": "falso", "nombre": "Hackeado", "color_acento": "#000000"},
    )
    assert r.status_code == 403
    await db.refresh(gym)
    assert gym.nombre == "Gimnasio Demo"


async def test_logo_is_stored_and_served(
    admin_panel: AsyncClient, client: AsyncClient, db: AsyncSession, gym: Gym, media: Path
) -> None:
    assert await save(admin_panel, logo=PNG) == "Marca guardada."
    await db.refresh(gym)
    url = gym.logo_url
    assert url is not None
    assert url.startswith(f"/media/logos/{gym.id}-") and url.endswith(".png")

    served = await client.get(url)
    assert served.status_code == 200
    assert served.content == PNG
    assert served.headers["content-type"] == "image/png"

    # La app recibe la misma URL por las dos rutas.
    assert (await client.get("/api/v1/gyms/by-code/DEMO01")).json()["logo_url"] == url
    assert url in (await admin_panel.get("/panel/marca")).text


async def test_new_logo_gets_new_url_and_old_file_is_removed(
    admin_panel: AsyncClient, client: AsyncClient, db: AsyncSession, gym: Gym, media: Path
) -> None:
    await save(admin_panel, logo=PNG)
    await db.refresh(gym)
    first = gym.logo_url
    assert first is not None

    # Guardar sin subir nada conserva el logo.
    await save(admin_panel, color="#FFB347")
    await db.refresh(gym)
    assert gym.logo_url == first

    await save(admin_panel, logo=JPEG)
    await db.refresh(gym)
    second = gym.logo_url
    assert second is not None and second != first and second.endswith(".jpg")
    assert [p.name for p in (media / "logos").iterdir()] == [second.rsplit("/", 1)[1]]
    assert (await client.get(first)).status_code == 404

    await save(admin_panel, logo=OTHER_PNG)
    await db.refresh(gym)
    assert gym.logo_url not in (first, second)


async def test_rejects_non_images_and_big_files(
    admin_panel: AsyncClient, db: AsyncSession, gym: Gym, media: Path
) -> None:
    assert await save(admin_panel, logo=b"<svg xmlns='http://www.w3.org/2000/svg'/>") == (
        "El logo debe ser una imagen PNG, JPEG o WebP."
    )
    too_big = PNG + b"\x00" * (1024 * 1024)
    assert await save(admin_panel, logo=too_big) == "El logo no puede pasar de 1 MB."
    await db.refresh(gym)
    assert gym.logo_url is None
    assert not (media / "logos").exists() or not any((media / "logos").iterdir())


async def test_remove_logo(
    admin_panel: AsyncClient, db: AsyncSession, gym: Gym, media: Path
) -> None:
    await save(admin_panel, logo=PNG)
    await db.refresh(gym)
    assert gym.logo_url is not None
    assert "Quitar el logo" in (await admin_panel.get("/panel/marca")).text

    assert await save(admin_panel, quitar=True) == "Marca guardada."
    await db.refresh(gym)
    assert gym.logo_url is None
    assert not any((media / "logos").iterdir())


async def test_low_contrast_accent_shows_warning(
    admin_panel: AsyncClient, db: AsyncSession, gym: Gym, media: Path
) -> None:
    page = await admin_panel.get("/panel/marca")
    assert 'id="contrast-warn" role="status" hidden' in page.text
    await save(admin_panel, color="#1A237E")
    page = await admin_panel.get("/panel/marca")
    assert 'id="contrast-warn" role="status" >' in page.text


def test_on_accent_picks_readable_text() -> None:
    assert on_accent("#C6F24E") == "#0C0E11"
    assert on_accent("#FFB347") == "#0C0E11"
    assert on_accent("#1A237E") == "#FFFFFF"


# --- Modo S3 (varios nodos): GV_S3_BUCKET ----------------------------------------

BUCKET = "gymvisual-logos-test"


@pytest.fixture
def s3(media: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Any]:
    """Bucket falso de moto; la app lo usa porque GV_S3_BUCKET está definido."""
    for var, value in {
        "AWS_ACCESS_KEY_ID": "testing",
        "AWS_SECRET_ACCESS_KEY": "testing",
        "AWS_DEFAULT_REGION": "us-east-1",
    }.items():
        monkeypatch.setenv(var, value)
    monkeypatch.delenv("AWS_PROFILE", raising=False)
    with mock_aws():
        gyms.s3_client.cache_clear()
        client = boto3.client("s3", region_name="us-east-1")
        client.create_bucket(Bucket=BUCKET)
        monkeypatch.setattr(get_settings(), "s3_bucket", BUCKET)
        yield client
    gyms.s3_client.cache_clear()


def keys(s3: Any) -> list[str]:
    return [o["Key"] for o in s3.list_objects_v2(Bucket=BUCKET).get("Contents", [])]


async def test_s3_logo_is_stored_in_bucket_and_served(
    admin_panel: AsyncClient, client: AsyncClient, db: AsyncSession, gym: Gym, media: Path, s3: Any
) -> None:
    assert await save(admin_panel, logo=PNG) == "Marca guardada."
    await db.refresh(gym)
    url = gym.logo_url
    assert url is not None
    # El contrato de la URL no cambia: la app Android no se entera del cambio de almacén.
    assert url.startswith(f"/media/logos/{gym.id}-") and url.endswith(".png")
    name = url.rsplit("/", 1)[1]

    assert keys(s3) == [f"logos/{name}"]
    head = s3.head_object(Bucket=BUCKET, Key=f"logos/{name}")
    assert head["ContentType"] == "image/png"
    assert not (media / "logos").exists()  # nada en disco local

    served = await client.get(url)
    assert served.status_code == 200
    assert served.content == PNG
    assert served.headers["content-type"] == "image/png"
    assert served.headers["cache-control"] == "public, max-age=31536000, immutable"


async def test_s3_replacing_and_removing_logo_deletes_old_objects(
    admin_panel: AsyncClient, client: AsyncClient, db: AsyncSession, gym: Gym, s3: Any
) -> None:
    await save(admin_panel, logo=PNG)
    await db.refresh(gym)
    first = gym.logo_url
    assert first is not None

    await save(admin_panel, logo=JPEG)
    await db.refresh(gym)
    second = gym.logo_url
    assert second is not None and second.endswith(".jpg")
    assert keys(s3) == [f"logos/{second.rsplit('/', 1)[1]}"]
    assert (await client.get(first)).status_code == 404
    jpg = await client.get(second)
    assert jpg.content == JPEG and jpg.headers["content-type"] == "image/jpeg"

    assert await save(admin_panel, quitar=True) == "Marca guardada."
    await db.refresh(gym)
    assert gym.logo_url is None
    assert keys(s3) == []


async def test_s3_custom_prefix(
    admin_panel: AsyncClient,
    client: AsyncClient,
    db: AsyncSession,
    gym: Gym,
    s3: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(get_settings(), "s3_prefix", "media/marca/")
    await save(admin_panel, logo=PNG)
    await db.refresh(gym)
    assert gym.logo_url is not None
    name = gym.logo_url.rsplit("/", 1)[1]
    assert keys(s3) == [f"media/marca/{name}"]
    assert (await client.get(gym.logo_url)).content == PNG


async def test_s3_media_rejects_unknown_or_invalid_names(client: AsyncClient, s3: Any) -> None:
    s3.put_object(Bucket=BUCKET, Key="logos/otro.txt", Body=b"secreto")
    missing = f"/media/logos/{'0' * 8}-{'0' * 4}-{'0' * 4}-{'0' * 4}-{'0' * 12}-{'a' * 12}.png"
    assert (await client.get(missing)).status_code == 404
    assert (await client.get("/media/logos/otro.txt")).status_code == 404
    assert (await client.get("/media/logos/../logos/otro.txt")).status_code == 404
    assert (await client.get("/media/otra/cosa.png")).status_code == 404
    assert (await client.post(missing)).status_code == 405


async def test_without_bucket_logos_stay_on_disk(
    admin_panel: AsyncClient, db: AsyncSession, gym: Gym, media: Path
) -> None:
    assert get_settings().s3_bucket is None
    await save(admin_panel, logo=PNG)
    await db.refresh(gym)
    assert gym.logo_url is not None
    assert (media / "logos" / gym.logo_url.rsplit("/", 1)[1]).read_bytes() == PNG
