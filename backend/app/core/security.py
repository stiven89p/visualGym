"""Contraseñas (argon2), JWT y tokens de refresco."""

import hashlib
import secrets
import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

import jwt
from pwdlib import PasswordHash

from app.core.config import get_settings

ALGORITHM = "HS256"
ACCESS_TTL = timedelta(minutes=15)
REFRESH_TTL = timedelta(days=30)
PANEL_SESSION_TTL = timedelta(hours=8)

_hasher = PasswordHash.recommended()
# Se verifica contra este hash cuando el correo no existe, para que la respuesta tarde lo mismo.
_DUMMY_HASH = _hasher.hash("gymvisual-dummy-password")


def utcnow() -> datetime:
    return datetime.now(UTC)


def as_utc(value: datetime) -> datetime:
    """SQLite devuelve fechas sin zona; todas se guardan en UTC."""
    return value if value.tzinfo else value.replace(tzinfo=UTC)


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verify_password(password: str, password_hash: str | None) -> bool:
    return _hasher.verify(password, password_hash or _DUMMY_HASH) and password_hash is not None


def create_token(subject: uuid.UUID, kind: str, ttl: timedelta, **claims: str) -> str:
    now = utcnow()
    payload: dict[str, Any] = {"sub": str(subject), "kind": kind, "iat": now, "exp": now + ttl}
    payload.update(claims)
    return jwt.encode(payload, get_settings().secret_key, algorithm=ALGORITHM)


def decode_token(token: str, kind: str) -> uuid.UUID | None:
    """Devuelve el id del usuario si el token es válido, no ha caducado y es del tipo pedido."""
    try:
        payload = jwt.decode(token, get_settings().secret_key, algorithms=[ALGORITHM])
        if payload.get("kind") != kind:
            return None
        return uuid.UUID(payload["sub"])
    except (jwt.PyJWTError, KeyError, ValueError):
        return None


def new_refresh_token() -> tuple[str, str]:
    """Token opaco para el teléfono y su hash para la base (nunca se guarda el token en claro)."""
    raw = secrets.token_urlsafe(48)
    return raw, hash_refresh_token(raw)


def hash_refresh_token(raw: str) -> str:
    return hashlib.sha256(raw.encode()).hexdigest()
