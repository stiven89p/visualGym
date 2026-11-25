# Despliegue en Render

La API y el panel se publican en [Render](https://render.com) como un servicio web Docker con una
base PostgreSQL administrada. Toda la configuración está en [`render.yaml`](../render.yaml)
(un *Blueprint*); Render da HTTPS sin configurar nada.

> Estado: la configuración está lista, pero todavía no se ha desplegado (falta conectar una cuenta
> de Render).

## Qué crea el Blueprint

| Recurso | Nombre | Detalle |
|---|---|---|
| Servicio web (Docker) | `gymvisual-api` | Imagen de `backend/Dockerfile`. Al arrancar aplica las migraciones (`alembic upgrade head`) y levanta uvicorn en el puerto `$PORT`. |
| PostgreSQL 16 | `gymvisual-db` | Base `gymvisual`, usuario `gymvisual`. |

Comprobación de salud: `GET /api/v1/health` (Render no da el servicio por bueno hasta que responde
200, y esa ruta también comprueba la base de datos).

Variables de entorno del servicio:

| Variable | Valor | Para qué |
|---|---|---|
| `GV_ENVIRONMENT` | `production` | Activa la cookie `Secure` del panel y exige una clave propia. |
| `GV_SECRET_KEY` | generada por Render | Firma los tokens. Si falta o tiene menos de 32 caracteres, la API no arranca. |
| `GV_DATABASE_URL` | la de `gymvisual-db` | Render la da como `postgresql://…`; la app la convierte sola a `postgresql+asyncpg://…`. |
| `GV_TIMEZONE` | `America/Bogota` | Zona del gimnasio para decidir qué es «hoy» en el panel. |
| `GV_MEDIA_DIR` | `/srv/media` | Carpeta de los logos subidos. |

Notas sobre la imagen (`backend/Dockerfile`):

- Corre con un usuario sin privilegios (`gymvisual`), no como root.
- Sin `--reload`. Con `--proxy-headers --forwarded-allow-ips='*'`: Render pone delante un proxy
  HTTPS, y así las URL que genera la app (los estilos del panel, por ejemplo) salen con `https://`.
- La misma imagen sirve para `docker compose` en local (usa el puerto 8000 si no hay `$PORT`).

## Pasos

1. **Subir el repositorio a GitHub** (si no lo está ya).
2. **Crear la cuenta en Render** y conectar GitHub (*Account settings → GitHub*), dándole acceso a
   este repositorio.
3. En el panel de Render: **New → Blueprint**, elegir el repositorio y la rama (`main`). Render lee
   `render.yaml`, enseña los dos recursos y pide confirmar con **Apply**.
4. Esperar a que la base y el servicio estén en verde (la primera vez tarda unos minutos). El
   registro del servicio debe mostrar las migraciones aplicadas y `Uvicorn running`.
5. **Probar la URL**: Render la asigna con el nombre del servicio, por ejemplo
   `https://gymvisual-api.onrender.com` (si el nombre está ocupado, añade un sufijo; la URL exacta
   aparece arriba en la página del servicio).
   - `https://…onrender.com/api/v1/health` → `{"status":"ok","database":"ok"}`
   - `https://…onrender.com/panel/` → pantalla de acceso del panel.

A partir de ahí, cada `git push` a `main` que cambie algo en `backend/` vuelve a desplegar.

### Datos de ejemplo (opcional)

El seed crea cuentas con la contraseña conocida `demo1234`, así que **se niega a correr con
`GV_ENVIRONMENT=production`**. Úsalo solo para una demostración, ejecutándolo desde el ordenador
contra la base de Render:

1. En Render, abrir `gymvisual-db` → **Connect → External Database URL** y copiarla.
2. Desde `backend/` (con el entorno de desarrollo instalado, ver README), en PowerShell:

   ```
   $env:GV_DATABASE_URL = "<External Database URL>?ssl=require"
   $env:GV_ENVIRONMENT = "development"
   .venv\Scripts\python -m app.seed
   Remove-Item Env:GV_DATABASE_URL, Env:GV_ENVIRONMENT
   ```

   El `?ssl=require` hace falta porque desde fuera Render solo acepta conexiones cifradas.

**Pendiente para un gimnasio real:** hoy solo el seed crea gimnasios y administradores (no hay
pantalla ni comando para dar de alta el primero). Mientras no exista, se puede usar el seed para la
demo y cambiar después nombre, color y logo en **Marca de la app**; pero sus cuentas tienen la
contraseña conocida `demo1234`, así que no sirve para datos reales.

### Conectar la app Android

La app lee la dirección de la API de `BuildConfig.API_BASE_URL` (`android/app/build.gradle.kts`).
La versión de depuración usa siempre `http://127.0.0.1:8000/api/v1/` (con `adb reverse`). La de
publicación (`release`) toma, por este orden:

1. La propiedad de Gradle `apiBaseUrl`: `gradlew.bat assembleRelease -PapiBaseUrl=https://…/api/v1/`
2. `gv.apiBaseUrl=…` en `android/local.properties` (o en `android/keystore.properties`).
3. Si no hay ninguna, `https://gymvisual-api.onrender.com/api/v1/`, la URL que dará este Blueprint.

Si Render asigna otra URL (por ejemplo con sufijo), generar el APK con esa:

```
cd android
gradlew.bat assembleRelease -PapiBaseUrl=https://gymvisual-api-xxxx.onrender.com/api/v1/
```

Debe ser `https://` y terminar en `/api/v1/` (si falta la barra final se añade sola). Con HTTPS ya
no hace falta `adb reverse`.

## Limitaciones del plan gratuito

- **El servicio se duerme** tras 15 minutos sin tráfico; la primera petición después tarda cerca de
  un minuto. La app lo aguanta porque guarda todo en el teléfono y sincroniza después.
- **La base gratuita caduca a los 30 días.** Para uso real, cambiar `plan:` de la base a uno de pago
  en `render.yaml`.
- **No hay disco persistente**: en el plan `free` el sistema de archivos se borra en cada despliegue
  o reinicio, así que **los logos subidos se pierden** (el nombre y el color sí se guardan, porque
  están en la base). Hay dos salidas:
  1. **Disco de Render (recomendado, de pago):** en `render.yaml`, cambiar el `plan:` del servicio a
     `starter` y quitar el comentario del bloque `disk` (`mountPath: /srv/media`, 1 GB). Los logos
     sobreviven a despliegues y reinicios. Con disco, Render no permite varias instancias ni
     despliegues sin corte (unos segundos fuera de servicio al desplegar).
  2. **Seguir gratis:** asumir que tras cada despliegue el administrador vuelve a subir el logo en
     **Marca de la app**; mientras tanto la app muestra las iniciales del gimnasio. Una mejora futura
     sería guardar los logos en un almacenamiento de objetos (S3, Cloudflare R2…) en vez de en disco.

## Seguridad en producción

- La cookie del panel (`gv_session`) y la de CSRF salen con `Secure`, `HttpOnly` y `SameSite=Lax`
  cuando `GV_ENVIRONMENT=production` (`app/web/session.py`).
- La API no arranca si `GV_SECRET_KEY` es la de desarrollo o tiene menos de 32 caracteres
  (`app/core/config.py`). Para invalidar todas las sesiones, generar otra clave en Render
  (*Environment → GV_SECRET_KEY → Generate*) y redesplegar.
- La base solo acepta conexiones con usuario y contraseña; si no se va a usar el seed desde fuera,
  se puede cerrar el acceso externo añadiendo `ipAllowList: []` a la base en `render.yaml`.
