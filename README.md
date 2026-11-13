# GYMVISUAL

App Android para socios, panel web para entrenadores y administradores, y una API común.
El plan completo está en [PLAN.md](PLAN.md) y el diseño de referencia en [design/](design/README.md).

## Levantar la API

Requiere Docker Desktop abierto.

```
docker compose up -d --build
```

- Salud: http://localhost:8000/api/v1/health
- Documentación de la API: http://localhost:8000/docs
- Panel: http://localhost:8000/panel/

## Trabajar en el backend sin Docker

```
cd backend
py -m venv .venv
.venv\Scripts\pip install -e ".[dev]"
copy .env.example .env
.venv\Scripts\uvicorn app.main:app --reload
```

Comprobaciones antes de subir cambios:

```
.venv\Scripts\ruff check .
.venv\Scripts\ruff format --check .
.venv\Scripts\mypy app
.venv\Scripts\pytest
```

Migraciones (con Postgres levantado):

```
.venv\Scripts\alembic revision --autogenerate -m "descripcion"
.venv\Scripts\alembic upgrade head
```

## App Android

Abrir la carpeta `android/` en Android Studio y pulsar Run. Desde la terminal:

```
cd android
gradlew.bat assembleDebug
```

El APK queda en `android/app/build/outputs/apk/debug/app-debug.apk`.
En el emulador, la app llama a la API en `http://10.0.2.2:8000` (el `localhost` del ordenador).
