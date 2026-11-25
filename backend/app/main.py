import os
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from app.api.v1.router import api_router
from app.core.config import get_settings
from app.web.router import WEB_DIR, panel_router


class MediaFiles(StaticFiles):
    """Archivos subidos (logos). La carpeta se lee de la configuración en cada petición."""

    def __init__(self) -> None:
        super().__init__(directory=None, check_dir=False)

    @property
    def all_directories(self) -> list[str | os.PathLike[str]]:
        return [get_settings().media_dir]

    @all_directories.setter
    def all_directories(self, _value: list[str | os.PathLike[str]]) -> None:
        pass


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    get_settings().media_dir.mkdir(parents=True, exist_ok=True)
    yield


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(title=f"{settings.app_name} API", version="0.1.0", lifespan=lifespan)
    app.include_router(api_router, prefix="/api/v1")
    app.include_router(panel_router, prefix="/panel")
    app.mount("/panel/static", StaticFiles(directory=WEB_DIR / "static"), name="panel_static")
    app.mount("/media", MediaFiles(), name="media")
    return app


app = create_app()
