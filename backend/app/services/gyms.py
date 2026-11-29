import asyncio
import hashlib
import re
import secrets
import uuid
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any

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


CONTENT_TYPES = {"png": "image/png", "jpg": "image/jpeg", "webp": "image/webp"}
# El nombre del archivo lleva el resumen del contenido: si cambia el logo, cambia la URL, así que
# la caché (CloudFront, la app) puede guardarlo sin fecha de caducidad práctica.
LOGO_CACHE_CONTROL = "public, max-age=31536000, immutable"


def logos_dir() -> Path:
    return get_settings().media_dir / LOGOS


def _logo_name(url: str | None) -> str | None:
    """Nombre del archivo de un logo subido por el panel, o None si la URL no es de las nuestras."""
    prefix = f"{MEDIA_URL}/{LOGOS}/"
    if not url or not url.startswith(prefix):
        return None
    name = url[len(prefix) :]
    return name if _LOGO_NAME.fullmatch(name) else None


def _write_file(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)


def _delete_file(path: Path) -> None:
    path.unlink(missing_ok=True)


# --- Logos en S3 (varios nodos) ----------------------------------------------------
# Con GV_S3_BUCKET los logos se guardan en s3://bucket/<GV_S3_PREFIX><nombre> y /media los lee de
# ahí: todos los nodos ven el mismo archivo y la URL pública (`/media/logos/...`) no cambia.


@lru_cache
def s3_client() -> Any:
    """Cliente de S3 con la cadena de credenciales por defecto (en AWS, el rol de la instancia)."""
    import boto3  # solo hace falta en modo S3

    return boto3.client("s3")


def _s3_key(name: str) -> str:
    return f"{get_settings().s3_prefix}{name}"


@dataclass(frozen=True)
class StoredLogo:
    data: bytes
    content_type: str


def _s3_put(name: str, data: bytes, ext: str) -> None:
    s3_client().put_object(
        Bucket=get_settings().s3_bucket,
        Key=_s3_key(name),
        Body=data,
        ContentType=CONTENT_TYPES[ext],
        CacheControl=LOGO_CACHE_CONTROL,
    )


def _s3_delete(name: str) -> None:
    s3_client().delete_object(Bucket=get_settings().s3_bucket, Key=_s3_key(name))


def _s3_get(name: str) -> StoredLogo | None:
    from botocore.exceptions import ClientError

    try:
        obj = s3_client().get_object(Bucket=get_settings().s3_bucket, Key=_s3_key(name))
    except ClientError as exc:
        if exc.response.get("Error", {}).get("Code") in ("NoSuchKey", "404"):
            return None
        raise
    body: bytes = obj["Body"].read()
    ext = name.rsplit(".", 1)[1]
    return StoredLogo(body, CONTENT_TYPES.get(ext) or str(obj.get("ContentType")))


async def read_logo_from_s3(name: str) -> StoredLogo | None:
    """Logo guardado en S3, o None si el nombre no es válido o no existe."""
    if not _LOGO_NAME.fullmatch(name):
        return None
    return await asyncio.to_thread(_s3_get, name)


async def _store_logo(name: str, data: bytes, ext: str) -> None:
    if get_settings().s3_bucket:
        await asyncio.to_thread(_s3_put, name, data, ext)
    else:
        await asyncio.to_thread(_write_file, logos_dir() / name, data)


async def _remove_logo(url: str | None) -> None:
    name = _logo_name(url)
    if name is None:
        return
    if get_settings().s3_bucket:
        await asyncio.to_thread(_s3_delete, name)
    else:
        await asyncio.to_thread(_delete_file, logos_dir() / name)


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
        await _store_logo(name, logo, ext)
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

    if old_url != gym.logo_url:
        await _remove_logo(old_url)
    return gym
