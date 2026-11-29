import os
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException
from fastapi.responses import Response
from fastapi.staticfiles import StaticFiles
from starlette.types import ASGIApp, Receive, Scope, Send

from app.api.v1.router import api_router
from app.core.config import get_settings
from app.services import gyms
from app.web.router import WEB_DIR, panel_router


class MediaFiles(StaticFiles):
    """Archivos subidos (logos). La carpeta se lee de la configuración en cada petición.

    Con `GV_S3_BUCKET` los logos se leen de S3 (todos los nodos ven los mismos); la URL pública
    `/media/logos/<nombre>` es la misma en los dos modos.
    """

    def __init__(self) -> None:
        super().__init__(directory=None, check_dir=False)

    @property
    def all_directories(self) -> list[str | os.PathLike[str]]:
        return [get_settings().media_dir]

    @all_directories.setter
    def all_directories(self, _value: list[str | os.PathLike[str]]) -> None:
        pass

    async def get_response(self, path: str, scope: Scope) -> Response:
        if not get_settings().s3_bucket:
            return await super().get_response(path, scope)
        if scope["method"] not in ("GET", "HEAD"):
            raise HTTPException(status_code=405, headers={"Allow": "GET, HEAD"})
        folder, _, name = path.replace(os.sep, "/").partition("/")
        logo = await gyms.read_logo_from_s3(name) if folder == gyms.LOGOS else None
        if logo is None:
            raise HTTPException(status_code=404)
        return Response(
            content=logo.data,
            media_type=logo.content_type,
            headers={"Cache-Control": gyms.LOGO_CACHE_CONTROL},
        )


class ViewerScheme:
    """Detrás de CloudFront → ALB (HTTP) la petición llega como `http`, aunque el usuario usó HTTPS.

    CloudFront manda `CloudFront-Forwarded-Proto` con el protocolo real del usuario; con él las
    URL que genera la app (estilos del panel, redirecciones) salen con `https://`.
    """

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] == "http":
            for key, value in scope["headers"]:
                if key == b"cloudfront-forwarded-proto" and value in (b"http", b"https"):
                    scope = {**scope, "scheme": value.decode()}
                    break
        await self.app(scope, receive, send)


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    if not get_settings().s3_bucket:
        get_settings().media_dir.mkdir(parents=True, exist_ok=True)
    yield


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(title=f"{settings.app_name} API", version="0.1.0", lifespan=lifespan)
    app.include_router(api_router, prefix="/api/v1")
    app.include_router(panel_router, prefix="/panel")
    app.mount("/panel/static", StaticFiles(directory=WEB_DIR / "static"), name="panel_static")
    app.mount("/media", MediaFiles(), name="media")
    app.add_middleware(ViewerScheme)
    return app


app = create_app()
