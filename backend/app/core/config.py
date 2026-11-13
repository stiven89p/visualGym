from functools import lru_cache
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Configuración leída de variables de entorno con prefijo GV_ (o del archivo .env)."""

    model_config = SettingsConfigDict(env_prefix="GV_", env_file=".env", extra="ignore")

    app_name: str = "GYMVISUAL"
    environment: Literal["development", "test", "production"] = "development"
    database_url: str = "postgresql+asyncpg://gymvisual:gymvisual@localhost:5432/gymvisual"
    secret_key: str = "dev-secret-change-me"


@lru_cache
def get_settings() -> Settings:
    return Settings()
