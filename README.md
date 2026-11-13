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

## Datos de ejemplo

```
docker compose exec api python -m app.seed
```

Crea dos gimnasios, cada uno con un administrador, un entrenador y un socio (contraseña `demo1234`):

| Gimnasio | Código | Cuentas |
|---|---|---|
| Gimnasio Demo | `DEMO01` | `admin.demo@example.com`, `entrenador.demo@example.com`, `socio.demo@example.com` |
| Titan Fitness | `TITAN2` | `admin.titan@example.com`, `entrenador.titan@example.com`, `socio.titan@example.com` |

El panel (http://localhost:8000/panel/) acepta entrenadores y administradores. Los socios se registran
desde la app con el código de su gimnasio (`POST /api/v1/auth/register`).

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

Nueva migración después de cambiar un modelo. Se genera dentro del contenedor y queda en
`backend/alembic/versions`; al arrancar, la API aplica las pendientes:

```
docker compose build api
docker compose run --rm -v "%cd%/backend/alembic/versions:/srv/alembic/versions" api alembic revision --autogenerate -m "descripcion"
```

## App Android

Abrir la carpeta `android/` en Android Studio y pulsar Run. Desde la terminal:

```
cd android
gradlew.bat assembleDebug
```

El APK queda en `android/app/build/outputs/apk/debug/app-debug.apk`.
En el emulador, la app llama a la API en `http://10.0.2.2:8000` (el `localhost` del ordenador).
