from functools import lru_cache
from pathlib import Path
from typing import Literal, Self

from pydantic import field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

DEV_SECRET = "dev-secret-change-me-solo-para-desarrollo"
ASYNC_DRIVER = "postgresql+asyncpg://"
# Esquemas que dan los servicios administrados (Render, Railway, Heroku) sin driver asíncrono.
_PLAIN_POSTGRES = ("postgres://", "postgresql://")


class Settings(BaseSettings):
    """Configuración leída de variables de entorno con prefijo GV_ (o del archivo .env)."""

    model_config = SettingsConfigDict(env_prefix="GV_", env_file=".env", extra="ignore")

    app_name: str = "GYMVISUAL"
    environment: Literal["development", "test", "production"] = "development"
    database_url: str = "postgresql+asyncpg://gymvisual:gymvisual@localhost:5433/gymvisual"
    secret_key: str = DEV_SECRET
    # Zona horaria del gimnasio: con ella el panel decide qué es «hoy» y cada día de la semana.
    timezone: str = "America/Bogota"
    # Carpeta de los archivos subidos (logos); se sirven en /media.
    media_dir: Path = Path("media")

    @field_validator("database_url")
    @classmethod
    def _use_asyncpg(cls, url: str) -> str:
        """`postgres://…` o `postgresql://…` pasan a `postgresql+asyncpg://…`, que usa la app."""
        for prefix in _PLAIN_POSTGRES:
            if url.startswith(prefix):
                return ASYNC_DRIVER + url.removeprefix(prefix)
        return url

    @property
    def is_production(self) -> bool:
        return self.environment == "production"

    @model_validator(mode="after")
    def _no_dev_secret_in_production(self) -> Self:
        if self.is_production and (self.secret_key == DEV_SECRET or len(self.secret_key) < 32):
            raise ValueError(
                "GV_SECRET_KEY debe ser una clave propia de 32+ caracteres en producción"
            )
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
