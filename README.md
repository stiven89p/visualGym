# GYMVISUAL

App Android para socios, panel web para entrenadores y administradores, y una API común.
El plan completo está en [PLAN.md](PLAN.md) y el diseño de referencia en [design/](design/README.md).

- **Manual de instalación y de uso** (socios, entrenadores y administradores): [docs/MANUAL.md](docs/MANUAL.md)
- **Despliegue en Render** con HTTPS: [docs/DESPLIEGUE.md](docs/DESPLIEGUE.md)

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

## Marca del gimnasio

Cada administrador cambia el nombre, el color y el logo de su gimnasio en el panel
(**Marca de la app**, http://localhost:8000/panel/marca). La app los lee de `GET /api/v1/gym/branding`.

Los logos se guardan como archivos en la carpeta `GV_MEDIA_DIR` y se sirven en `/media/...`.
Con Docker esa carpeta es el volumen `media` (montado en `/srv/media`), así que sobrevive a
`docker compose up --build`; `docker compose down -v` la borra junto con la base de datos.
Sin Docker se usa `backend/media/`.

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

### Conectar la app con la API

En desarrollo la app llama a `http://127.0.0.1:8000`, que llega a la API del ordenador por un túnel
de adb. Con el emulador abierto (o un teléfono conectado por USB) y la API levantada:

```
%LOCALAPPDATA%\Android\Sdk\platform-tools\adb reverse tcp:8000 tcp:8000
```

Hay que repetirlo cada vez que se reinicia el emulador o se reconecta el teléfono. Si la app dice
"No se pudo conectar con el servidor", casi siempre falta este paso o la API no está levantada.

Para probar: en la app, "Tengo un código de mi gimnasio" y el código `DEMO01` o `TITAN2`; o entrar
con `socio.demo@example.com` / `demo1234`.
