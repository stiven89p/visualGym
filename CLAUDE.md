# GYMVISUAL

App Android para socios + panel web para entrenadores/admins + API común. Plan completo en `PLAN.md`, diseño en `design/`.

## Estructura
- `backend/` — FastAPI + SQLAlchemy 2 async + Alembic + PostgreSQL 16. Python 3.12.
  - `/api/v1` = JSON + JWT (app). `/panel` = HTML Jinja2 + HTMX con cookie (entrenadores/admins).
  - Roles: `socio`, `entrenador`, `admin`; cada ruta usa `require_role(...)`.
- `android/` — Kotlin, Jetpack Compose, Material 3, MVVM, Retrofit, Room, Hilt. minSdk 26.
- `docker-compose.yml` — API (:8000) + Postgres (:5433 desde Windows; dentro de Docker es `db:5432`).

## Comandos (Windows)
Levantar todo: `docker compose up -d --build`. Datos de ejemplo: `docker compose exec api python -m app.seed` (contraseña `demo1234`, códigos `DEMO01` y `TITAN2`).

Comprobaciones del backend antes de dar algo por terminado (desde `backend/`):
```
.venv\Scripts\ruff check .
.venv\Scripts\ruff format --check .
.venv\Scripts\mypy app
.venv\Scripts\pytest
```

Migración tras cambiar un modelo (se genera en el contenedor):
```
docker compose build api
docker compose run --rm -v "%cd%/backend/alembic/versions:/srv/alembic/versions" api alembic revision --autogenerate -m "descripcion"
```

Android: `cd android && gradlew.bat assembleDebug`. Para que la app llegue a la API:
`%LOCALAPPDATA%\Android\Sdk\platform-tools\adb reverse tcp:8000 tcp:8000` (repetir al reiniciar el emulador).

## Reglas
- Textos de interfaz y mensajes de usuario en español.
- Sin conexión es requisito clave: sesiones y series se crean en el teléfono con UUID del cliente y se sincronizan con `POST /api/v1/sync` (upsert idempotente por UUID).
- No editar a mano `backend/.venv`, `android/build`, `android/app/build` ni `android/.gradle` (generados; un hook lo bloquea).
- Los archivos `.py` del backend se formatean solos con `ruff format` tras editarlos.
