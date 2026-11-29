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
    # Con varios nodos los logos van a S3: si hay bucket, /media lee de ahí y no de media_dir.
    # Las credenciales salen del rol de la instancia (cadena por defecto de boto3), nunca de aquí.
    s3_bucket: str | None = None
    s3_prefix: str = "logos/"
    # TLS con la base (RDS con rds.force_ssl=1): "require" cifra la conexión de asyncpg.
    database_ssl: Literal["disable", "require", "verify-ca", "verify-full"] | None = None
    # Nodo que atiende (los da el user_data desde IMDSv2); /health los devuelve como evidencia.
    instance_id: str | None = None
    az: str | None = None

    @field_validator("database_url")
    @classmethod
    def _use_asyncpg(cls, url: str) -> str:
        """`postgres://…` o `postgresql://…` pasan a `postgresql+asyncpg://…`, que usa la app."""
        for prefix in _PLAIN_POSTGRES:
            if url.startswith(prefix):
                return ASYNC_DRIVER + url.removeprefix(prefix)
        return url

    @property
    def database_connect_args(self) -> dict[str, str]:
        """Argumentos de conexión para asyncpg (solo `ssl`, y solo con PostgreSQL)."""
        if self.database_ssl and self.database_url.startswith(ASYNC_DRIVER):
            return {"ssl": self.database_ssl}
        return {}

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
