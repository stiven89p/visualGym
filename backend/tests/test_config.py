"""Configuración para producción: URL de la base de Render y clave secreta obligatoria."""

import pytest
from pydantic import ValidationError

from app.core.config import DEV_SECRET, Settings

SECRET = "x" * 40


@pytest.mark.parametrize(
    ("given", "expected"),
    [
        (
            "postgres://u:p@dpg-abc-a/gymvisual",
            "postgresql+asyncpg://u:p@dpg-abc-a/gymvisual",
        ),
        (
            "postgresql://u:p@dpg-abc-a.oregon-postgres.render.com:5432/gymvisual",
            "postgresql+asyncpg://u:p@dpg-abc-a.oregon-postgres.render.com:5432/gymvisual",
        ),
        (
            "postgresql+asyncpg://gymvisual:gymvisual@db:5432/gymvisual",
            "postgresql+asyncpg://gymvisual:gymvisual@db:5432/gymvisual",
        ),
        ("sqlite+aiosqlite:///:memory:", "sqlite+aiosqlite:///:memory:"),
    ],
)
def test_database_url_uses_asyncpg(given: str, expected: str) -> None:
    assert Settings(database_url=given, _env_file=None).database_url == expected  # type: ignore[call-arg]


@pytest.mark.parametrize("secret", [DEV_SECRET, "corta"])
def test_production_rejects_weak_secret(secret: str) -> None:
    with pytest.raises(ValidationError, match="GV_SECRET_KEY"):
        Settings(environment="production", secret_key=secret, _env_file=None)  # type: ignore[call-arg]


def test_production_reads_render_variables(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("GV_ENVIRONMENT", "production")
    monkeypatch.setenv("GV_SECRET_KEY", SECRET)
    monkeypatch.setenv("GV_DATABASE_URL", "postgresql://u:p@dpg-abc-a/gymvisual")
    monkeypatch.setenv("GV_TIMEZONE", "America/Bogota")
    monkeypatch.setenv("GV_MEDIA_DIR", "/srv/media")
    s = Settings(_env_file=None)  # type: ignore[call-arg]
    assert s.is_production
    assert s.database_url == "postgresql+asyncpg://u:p@dpg-abc-a/gymvisual"
    assert str(s.media_dir).replace("\\", "/") == "/srv/media"


def test_production_is_not_the_default(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("GV_ENVIRONMENT", raising=False)
    assert not Settings(_env_file=None).is_production  # type: ignore[call-arg]


def test_database_ssl_only_for_postgres(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("GV_DATABASE_SSL", "require")
    pg = Settings(database_url="postgresql://u:p@rds.amazonaws.com/gymvisual", _env_file=None)  # type: ignore[call-arg]
    assert pg.database_connect_args == {"ssl": "require"}
    lite = Settings(database_url="sqlite+aiosqlite:///:memory:", _env_file=None)  # type: ignore[call-arg]
    assert lite.database_connect_args == {}
    monkeypatch.delenv("GV_DATABASE_SSL")
    assert (
        Settings(database_url="postgresql://u:p@h/db", _env_file=None).database_connect_args == {}
    )  # type: ignore[call-arg]


def test_aws_variables(monkeypatch: pytest.MonkeyPatch) -> None:
    for var, value in {
        "GV_S3_BUCKET": "gymvisual-logos-1",
        "GV_INSTANCE_ID": "i-0abc",
        "GV_AZ": "us-east-1a",
    }.items():
        monkeypatch.setenv(var, value)
    settings = Settings(_env_file=None)  # type: ignore[call-arg]
    assert (settings.s3_bucket, settings.s3_prefix) == ("gymvisual-logos-1", "logos/")
    assert (settings.instance_id, settings.az) == ("i-0abc", "us-east-1a")
