<div align="center">

# 🏋️ GymVisual

Plataforma para gimnasios: app Android para los socios, panel web para entrenadores y administradores, y una API común en FastAPI.

![Kotlin](https://img.shields.io/badge/Kotlin-Jetpack%20Compose-7F52FF?logo=kotlin&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-Python%203.12-009688?logo=fastapi&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16-4169E1?logo=postgresql&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-Compose-2496ED?logo=docker&logoColor=white)
![Terraform](https://img.shields.io/badge/Terraform-AWS-844FBA?logo=terraform&logoColor=white)

<img src="docs/entregable-final/evidencias/evid_11_app_android.png" alt="Pantalla Hoy de la app Android" width="260" />
<!-- Aquí van más capturas: el panel del entrenador y la pantalla de rutina en curso de la app -->

</div>

Proyecto final en equipo de una materia de Ingeniería de Sistemas.

## Qué hace

- **App del socio (Android):** muestra la rutina del día, registra peso, repeticiones y descansos, y sigue el progreso semanal. Guarda los datos en el teléfono para funcionar sin conexión.
- **Panel web:** entrenadores y administradores gestionan socios, ejercicios y planes de entrenamiento, y ven un resumen con estadísticas.
- **Marca por gimnasio:** cada gimnasio cambia su nombre, color y logo, y la app los toma de la API.
- **Seguridad:** JWT con token de refresco en la app, sesión con cookie y protección CSRF en el panel, contraseñas con argon2 y permisos por rol.

## Tecnologías

| Parte | Herramientas |
|---|---|
| App | Kotlin, Jetpack Compose, Room, Hilt |
| API y panel | FastAPI, SQLAlchemy 2 (async), Alembic, Jinja2, HTMX |
| Datos | PostgreSQL 16 |
| Calidad | pytest (141 pruebas), ruff, mypy |
| Despliegue | Docker, Render, AWS con Terraform |

## Arquitectura en AWS

API en EC2 con Auto Scaling en dos zonas, balanceador de carga, RDS PostgreSQL Multi-AZ en subredes privadas, CloudFront con WAF y monitoreo en CloudWatch. Todo se crea y se destruye con Terraform (`infra/terraform`).

<img src="docs/entregable-final/diagramas/b_to_be.png" alt="Arquitectura en AWS" width="100%" />

## Documentación

- **Plan de desarrollo:** [PLAN.md](PLAN.md)
- **Diseño de referencia:** [design/](design/README.md)
- **Manual de instalación y de uso** (socios, entrenadores y administradores): [docs/MANUAL.md](docs/MANUAL.md)
- **Despliegue en Render** con HTTPS: [docs/DESPLIEGUE.md](docs/DESPLIEGUE.md)
- **Despliegue en AWS:** [infra/COMO_DESPLEGAR.md](infra/COMO_DESPLEGAR.md)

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
