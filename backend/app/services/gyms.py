import asyncio
import hashlib
import re
import secrets
import uuid
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.models.gym import Gym

# Sin 0/O ni 1/I/L: el código se dicta o se copia a mano.
CODE_ALPHABET = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"
CODE_LENGTH = 6


def normalize_code(code: str) -> str:
    return code.strip().upper()


async def get_by_code(db: AsyncSession, code: str) -> Gym | None:
    result: Gym | None = await db.scalar(select(Gym).where(Gym.codigo == normalize_code(code)))
    return result


async def generate_code(db: AsyncSession) -> str:
    while True:
        code = "".join(secrets.choice(CODE_ALPHABET) for _ in range(CODE_LENGTH))
        if await get_by_code(db, code) is None:
            return code


async def create_gym(db: AsyncSession, nombre: str, codigo: str | None = None) -> Gym:
    gym = Gym(nombre=nombre, codigo=normalize_code(codigo) if codigo else await generate_code(db))
    db.add(gym)
    await db.flush()
    return gym


# --- Marca de la app -------------------------------------------------------------

MEDIA_URL = "/media"
LOGOS = "logos"
MAX_LOGO_BYTES = 1024 * 1024
MAX_NAME = 120
_HEX_COLOR = re.compile(r"#[0-9A-Fa-f]{6}")
_LOGO_NAME = re.compile(r"[0-9a-f-]{36}-[0-9a-f]{12}\.(png|jpg|webp)")


class BrandingError(ValueError):
    """Dato de marca no válido; el mensaje se muestra tal cual en el panel."""


def normalize_color(text: str) -> str:
    """`#c6f24e` → `#C6F24E`. Solo se acepta `#RRGGBB`."""
    color = text.strip()
    if not _HEX_COLOR.fullmatch(color):
        raise BrandingError("El color debe tener el formato #RRGGBB")
    return color.upper()


def normalize_name(text: str) -> str:
    name = text.strip()
    if not 1 <= len(name) <= MAX_NAME:
        raise BrandingError(f"El nombre debe tener entre 1 y {MAX_NAME} caracteres")
    return name


def image_extension(data: bytes) -> str | None:
    """Extensión según la firma del archivo (PNG, JPEG o WebP), o None si no es una de ellas."""
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png"
    if data.startswith(b"\xff\xd8\xff"):
        return "jpg"
    if len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "webp"
    return None


def logos_dir() -> Path:
    return get_settings().media_dir / LOGOS


def _logo_path(url: str | None) -> Path | None:
    """Archivo de un logo subido por el panel, o None si la URL no es de las nuestras."""
    prefix = f"{MEDIA_URL}/{LOGOS}/"
    if not url or not url.startswith(prefix) or not _LOGO_NAME.fullmatch(url[len(prefix) :]):
        return None
    return logos_dir() / url[len(prefix) :]


def _write_file(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)


def _delete_file(path: Path) -> None:
    path.unlink(missing_ok=True)


async def update_branding(
    db: AsyncSession,
    gym_id: uuid.UUID,
    *,
    nombre: str,
    color_acento: str,
    logo: bytes | None = None,
    quitar_logo: bool = False,
) -> Gym:
    """Cambia nombre, color y logo del gimnasio. Un logo nuevo recibe una URL nueva.

    El nombre del archivo lleva un resumen del contenido, así la app sabe que cambió sin
    tener que volver a descargarlo. El archivo anterior se borra al reemplazarlo o quitarlo.
    """
    nombre = normalize_name(nombre)
    color_acento = normalize_color(color_acento)
    new_url: str | None = None
    if logo:
        if len(logo) > MAX_LOGO_BYTES:
            raise BrandingError("El logo no puede pasar de 1 MB")
        ext = image_extension(logo)
        if ext is None:
            raise BrandingError("El logo debe ser una imagen PNG, JPEG o WebP")
        name = f"{gym_id}-{hashlib.sha256(logo).hexdigest()[:12]}.{ext}"
        await asyncio.to_thread(_write_file, logos_dir() / name, logo)
        new_url = f"{MEDIA_URL}/{LOGOS}/{name}"

    gym = await db.get(Gym, gym_id)
    if gym is None:
        raise LookupError("Gimnasio no encontrado")
    old_url = gym.logo_url
    gym.nombre = nombre
    gym.color_acento = color_acento
    if new_url:
        gym.logo_url = new_url
    elif quitar_logo:
        gym.logo_url = None
    await db.commit()

    old_path = _logo_path(old_url) if old_url != gym.logo_url else None
    if old_path is not None:
        await asyncio.to_thread(_delete_file, old_path)
    return gym
