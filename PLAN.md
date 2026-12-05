# GYMVISUAL — Plan de desarrollo

Fecha: 13/11/2026 · Diseño de referencia: [`design/`](design/README.md)

## 1. Qué vamos a construir

Tres piezas que comparten un solo backend:

| Pieza | Para quién | Tecnología |
|---|---|---|
| **API** | La app y el panel | FastAPI (Python) + PostgreSQL |
| **App del socio** | Socios del gimnasio | Android Studio · Kotlin + Jetpack Compose |
| **Panel web** | Entrenadores y administradores | FastAPI sirviendo HTML (Jinja2 + HTMX) |

```
          ┌───────────────────────────┐
App Android ──JSON /api/v1──▶│                           │
(Kotlin, Room offline)       │   FastAPI                 │──▶ PostgreSQL
                             │   ├─ /api/v1  (JSON + JWT)│
Navegador ──HTML /panel────▶ │   └─ /panel   (Jinja2 +   │
(entrenador / admin)         │                HTMX, cookie)
                             └───────────────────────────┘
```

**Por qué el panel en FastAPI con Jinja2 + HTMX:** un solo proyecto, un solo despliegue y un solo lenguaje para la parte web. HTMX da los filtros, selecciones y botones sin recargar (lo que se ve en el diseño) sin montar React. Si más adelante hace falta una SPA, la API JSON ya existe.

## 2. Decisiones técnicas

### Backend
- **Python 3.12, FastAPI, Uvicorn.**
- **SQLAlchemy 2 (async) + Alembic** para modelos y migraciones.
- **PostgreSQL 16** (SQLite solo para tests rápidos si hace falta).
- **Pydantic v2** para esquemas y configuración (`pydantic-settings`, variables en `.env`).
- **Autenticación:**
  - App: JWT de acceso (15 min) + token de refresco (30 días), guardado en el teléfono con DataStore cifrado.
  - Panel: sesión con cookie `HttpOnly` + protección CSRF en formularios.
  - Contraseñas con `argon2` (`passlib` o `pwdlib`).
- **Roles:** `socio`, `entrenador`, `admin`. Dependencia `require_role(...)` en cada ruta.
- **Archivos (logo del gimnasio):** carpeta local en desarrollo; en AWS, bucket S3 (se activa con `GV_S3_BUCKET`).
- **Calidad:** `ruff` (lint + formato), `mypy`, `pytest` + `httpx` para tests de la API.
- **Docker Compose** para levantar API + Postgres con un comando.

### App Android
- **Kotlin, Jetpack Compose, Material 3** con los colores del diseño (fondo `#0C0E11`, acento `#C6F24E`).
- **Arquitectura MVVM:** pantallas Compose → ViewModel → Repositorio → (Room + Retrofit).
- **Retrofit + OkHttp + kotlinx.serialization** para la API (interceptor que añade y refresca el JWT).
- **Room** como base local: la rutina asignada y las series registradas viven en el teléfono.
- **WorkManager** para sincronizar cuando vuelve la señal.
- **Hilt** para inyección de dependencias. **Navigation Compose** entre pantallas.
- **minSdk 26** (Android 8), targetSdk el actual.

### Sin conexión (requisito clave del diseño)
1. La app descarga el plan asignado y lo guarda en Room.
2. Cada sesión y cada serie se crean en el teléfono con un **UUID generado en el cliente** y estado `pendiente`.
3. WorkManager envía lo pendiente a `POST /api/v1/sync` en lote.
4. El servidor hace *upsert* por UUID: reenviar lo mismo no duplica nada (idempotente).
5. La app marca como `sincronizado` lo que el servidor confirmó.

## 3. Modelo de datos

**Varios gimnasios, una sola base de datos.** Todas las tablas de negocio llevan `gym_id` y cada consulta filtra por el gimnasio del usuario que la hace, así ningún gimnasio ve los socios, planes ni ejercicios de otro. Cada gimnasio tiene su propia marca (nombre, logo, color).

**Autoinscripción con código.** Cada gimnasio tiene un `codigo` corto (p. ej. `DEMO01`) que reparte a sus socios. El socio se registra solo desde la app con ese código y queda inscrito en ese gimnasio. Entrenadores y administradores no se autoinscriben: los crea el administrador (el primero de cada gimnasio se crea al dar de alta el gimnasio).

En la base las tablas van en plural (`gyms`, `users`…) porque `user` es palabra reservada en PostgreSQL.

| Tabla | Campos principales |
|---|---|
| `gym` | id, nombre, codigo (único, para la autoinscripción), logo_url, color_acento |
| `user` | id, gym_id, rol, email (único), password_hash, nombre, entrenador_id (para socios), activo, creado_en |
| `exercise` | id, gym_id, nombre, grupo_muscular, equipo |
| `plan` | id, gym_id, nombre, sesiones_por_semana, creado_por |
| `plan_exercise` | id, plan_id, exercise_id, orden, series, reps (texto: "10" o "45 s"), peso_objetivo_kg (nulo = peso corporal) |
| `plan_assignment` | id, socio_id, plan_id, desde, hasta (nulo = vigente) |
| `workout_session` | id (UUID del cliente), socio_id, plan_id, iniciada_en, terminada_en, recibida_en |
| `set_log` | id (UUID del cliente), session_id, exercise_id, n_serie, peso_kg, reps, hecha_en |
| `notice` | id, gym_id, socio_id, enviado_por, tipo ("inactividad"), creado_en |

Cálculos que salen de estas tablas (no se guardan, se consultan):
- **Adherencia** = sesiones hechas ÷ sesiones previstas por el plan en el periodo.
- **Inactivos** = socios cuya última `workout_session` tiene más de 10 días.
- **Mejor marca / progreso** = máximo `peso_kg` por ejercicio y semana.

## 4. API (primera versión)

Prefijo `/api/v1`. Documentación automática en `/docs`.

| Área | Rutas | Quién |
|---|---|---|
| Auth | `POST /auth/register` (socio, con código del gimnasio), `POST /auth/login`, `POST /auth/refresh`, `POST /auth/logout` | todos |
| Yo | `GET /me`, `GET /me/today` (rutina de hoy + semana), `GET /me/progress?exercise_id=` | socio |
| Plan del socio | `GET /me/plan` (plan vigente con ejercicios, para guardar offline) | socio |
| Sincronización | `POST /sync` (lote de sesiones y series) | socio |
| Gimnasio | `GET /gyms/by-code/{codigo}` (nombre, logo y color, sin iniciar sesión: valida el código al registrarse), `GET /gym` (incluye el código) | todos · entrenador, admin |
| Socios | `GET /members?filter=noplan&q=` (`low` y `away` en la fase 4), `GET /members/{id}` | entrenador, admin |
| Planes | CRUD `/plans`, filas en `/plans/{id}/exercises`, `POST /plans/{id}/assign` | entrenador, admin |
| Ejercicios | CRUD `/exercises?group=&q=` | entrenador, admin |
| Resumen | `GET /stats/overview`, `GET /stats/attendance?days=7` | admin |
| Avisos | `POST /members/{id}/notice` | admin |
| Marca | `PUT /gym/branding`, `POST /gym/logo` | admin |

El panel web llama a los mismos servicios internos (no por HTTP), así la lógica está en un solo sitio.

## 5. Estructura del repositorio

```
visualGym/
├── PLAN.md
├── design/                  # pantallas del canvas (referencia)
├── backend/
│   ├── app/
│   │   ├── main.py          # crea la app, monta /api/v1 y /panel
│   │   ├── core/            # config, seguridad (JWT, hashing), dependencias
│   │   ├── db/              # sesión SQLAlchemy, base
│   │   ├── models/          # tablas
│   │   ├── schemas/         # Pydantic (entrada/salida)
│   │   ├── services/        # lógica: planes, sync, estadísticas
│   │   ├── api/v1/          # routers JSON
│   │   └── web/             # routers del panel + templates/ + static/
│   ├── alembic/
│   ├── tests/
│   ├── pyproject.toml
│   └── Dockerfile
├── android/                 # proyecto de Android Studio
│   └── app/src/main/java/.../
│       ├── data/            # Room, Retrofit, repositorios, sync
│       ├── ui/              # theme, login, hoy, rutina, progreso
│       └── di/              # módulos Hilt
├── infra/                   # despliegue en AWS
│   ├── terraform/           # VPC, ALB, ASG, RDS, S3, CloudFront, alarmas, presupuesto
│   ├── deploy.sh · seed.sh · evidencias.sh · prueba_funcional.py
│   ├── evidencias/          # salidas reales del despliegue
│   └── COMO_DESPLEGAR.md    # guía para desplegar en otra cuenta
├── docs/
│   ├── MANUAL.md            # instalación y uso
│   └── entregable-final/    # documento del curso (generador, .docx y .pdf)
└── docker-compose.yml       # api + postgres
```

## 6. Fases

Estimación pensando en 1–2 personas a tiempo parcial. Cada fase termina con algo que se puede probar.

### Fase 0 · Base del proyecto (semana 1)
- [x] Repositorio git, `.gitignore`, este plan.
- [x] `docker-compose.yml` con Postgres; esqueleto FastAPI con `/health`.
- [x] Alembic configurado; `ruff`, `mypy` y `pytest` funcionando.
- [x] Proyecto Android vacío con Compose, tema GYMVISUAL y navegación entre 4 pantallas vacías.

**Listo cuando:** `docker compose up` levanta la API y la app abre en el emulador.

### Fase 1 · Usuarios y acceso (semanas 2–3)
- [x] Modelos `gym` y `user`, migración inicial, script de datos de ejemplo (`seed`).
- [x] Autoinscripción del socio con el código del gimnasio.
- [x] Login, refresco y logout con JWT; `require_role`.
- [x] Login del panel con cookie.
- [x] Android: inicio de sesión y registro con código reales, token guardado, cierre de sesión.
- [x] Tests: registro con código, login correcto/incorrecto, acceso por rol, un gimnasio no ve datos de otro.

**Listo cuando:** un socio se registra con el código de su gimnasio y entra desde la app, y un entrenador entra al panel.

### Fase 2 · Ejercicios y planes (semanas 3–5)
- [x] Modelos `exercise`, `plan`, `plan_exercise`, `plan_assignment`.
- [x] API CRUD de ejercicios y planes; asignar plan a socio.
- [x] Panel: **Ejercicios** (filtro por grupo), **Planes** (crear, editar, quitar ejercicios), **Mis socios** (lista, filtros, asignar plan).
- [x] Tests de servicios de planes.

**Listo cuando:** un entrenador crea un plan desde el panel y se lo asigna a un socio.

Notas de lo construido:
- El panel guarda cada cambio al momento (no hay «Guardar plan» ni «Deshacer» como en el diseño).
- «Mis socios» muestra todos los socios del gimnasio; repartir socios entre entrenadores queda pendiente.
- El filtro «Sin plan» ya funciona. «Adherencia baja» y la columna de adherencia llegan en la fase 4, cuando haya sesiones registradas.
- No se puede borrar un plan que tenga socios, ni un ejercicio que esté en algún plan.

### Fase 3 · Entrenar sin conexión (semanas 5–7) — la más delicada
- [x] Modelos `workout_session` y `set_log`; `POST /sync` idempotente.
- [x] `GET /me/today` y `GET /me/plan`.
- [x] Android: Room con el plan y las series; pantalla **Hoy**; pantalla **Rutina** con − / +, registrar serie, cronómetro de descanso, siguiente ejercicio y resumen final.
- [x] WorkManager: sincroniza al recuperar red; aviso "Sin conexión" en la rutina.
- [x] Tests: reenviar el mismo lote no duplica; series que llegan desordenadas.

**Listo cuando:** se hace una rutina entera en modo avión y aparece en el servidor al volver la señal.

Notas de lo construido:
- `POST /sync` valida cada sesión y serie por separado: una inválida vuelve en `rechazadas` sin tumbar el lote.
- Borrar un ejercicio lo archiva (nunca se borra): así no se pierden series hechas sin conexión.
- En el emulador, WorkManager no envía solo al volver la señal porque su red no tiene salida a internet; en un teléfono real sí. Para probar: `adb shell cmd jobscheduler run -f -n androidx.work.systemjobscheduler com.gymvisual.app <id>`.
- La semana de «Hoy» combina lo entrenado en el teléfono con `GET /me/today`. Con la app abierta, lo pendiente se envía al entrar a «Hoy», sin esperar a WorkManager.


### Fase 4 · Progreso y estadísticas (semanas 7–8)
- [x] Servicios de adherencia, asistencia, inactivos y mejor marca.
- [x] Android: pantalla **Progreso** (indicadores, gráfica por ejercicio, asistencia semanal).
- [x] Panel admin: **Resumen**, **Socios** (filtros por estado), **Enviar aviso**.
- [x] Panel entrenador: adherencia por socio.

**Listo cuando:** los números del panel coinciden con lo que hicieron los socios de ejemplo.

Notas de lo construido:
- Adherencia = días entrenados en las últimas 4 semanas ÷ sesiones previstas (desde la asignación si es más reciente, mínimo una semana), con tope de 100 %. Varias sesiones el mismo día cuentan como un día.
- Estados: «Sin plan», «Sin asistir» (más de 10 días sin entrenar, o sin estrenarse desde la inscripción) y «Activo».
- Los días se cuentan en la zona del gimnasio (`GV_TIMEZONE`, por defecto `America/Bogota`); en la app, en la del teléfono.
- Los avisos solo quedan registrados (no llegan al teléfono): el botón pasa a «Aviso enviado» durante 7 días.
- El admin asigna el entrenador de cada socio desde su reporte; «Agregar socio» no existe (los socios se inscriben con el código).
- Reporte por socio (`/panel/socios/{id}`): indicadores, gráficas SVG de asistencia y progreso, últimas sesiones; el admin puede desactivar y reactivar socios (filtro «Inactivos»).


### Fase 5 · Marca del gimnasio (semana 9)
- [x] Panel admin: **Marca de la app** (nombre, logo, color con vista previa).
- [x] Android: lee `GET /gym/branding` y aplica el color y el logo.

Notas de lo construido:
- `GET /gym/branding` devuelve la marca del gimnasio de quien llama (cualquier rol); `GET /gyms/by-code/{codigo}` sigue sirviendo para la pantalla de registro.
- El logo es PNG, JPEG o WebP de hasta 1 MB (se comprueba la firma del archivo, no solo la extensión). Se guarda en `GV_MEDIA_DIR` y se sirve en `/media/logos/<gimnasio>-<resumen>.<ext>`: cada logo nuevo tiene una URL nueva, y el archivo anterior se borra al cambiarlo o quitarlo.
- Sin logo, el panel muestra las iniciales del gimnasio sobre el color principal.
- El color se guarda como `#RRGGBB` en mayúsculas. El texto sobre el acento (oscuro o blanco) se elige por contraste, y el panel avisa si el color se ve poco sobre el fondo oscuro (contraste menor de 3:1).
- El código del gimnasio se muestra pero no se puede cambiar.
- Con varios servidores (AWS), el logo se guarda en S3 y `/media/...` lo sirve desde ahí, así la URL no cambia para la app.

### Fase 6 · Cierre (semanas 9–10)
- [x] Pruebas de punta a punta con los tres roles.
- [x] Revisión de accesibilidad (contraste, tamaños táctiles, lectores de pantalla); falta probar con TalkBack en un teléfono.
- [x] Despliegue de la API (Docker en un VPS o servicio como Railway/Render) con HTTPS (configuración de Render lista; falta conectar la cuenta).
- [x] APK firmado para instalar en teléfonos de prueba.
- [x] Manual corto de instalación y de uso.

### Fase 7 · Entrega final de Infraestructura de TI (semanas 10–11)
- [x] Backend listo para varios nodos: logos en S3, migraciones con candado de Postgres, `/health` dice qué instancia y zona responde, TLS hacia la base.
- [x] Terraform: VPC en 2 zonas (subredes pública, app y datos), ALB, ASG de 2–4 EC2, RDS PostgreSQL 16, S3, ECR, Secrets Manager, CloudFront con HTTPS, 5 alarmas con SNS, dashboard y presupuesto de 15 US$. Acceso a los nodos por SSM, sin SSH.
- [x] Despliegue real en la cuenta del equipo, prueba funcional (login, sync idempotente, logo en S3 desde los dos nodos) y evidencias en `infra/evidencias/`.
- [x] `terraform destroy` con verificación: 68 recursos borrados, 0 recursos que cobren.
- [x] Documento final (`docs/entregable-final/`): 12 capítulos, 25 páginas de contenido, APA 7, declaración del uso de IA.
- [x] Guía para desplegar la demo en otra cuenta: `infra/COMO_DESPLEGAR.md`.
- [ ] Escribir la revisión personal de cada integrante en la declaración de IA (`generar_docx.js`) y regenerar el PDF.
- [ ] Verificar el dato de la SIC sobre transferencias a Estados Unidos (capítulo 6).
- [ ] Desplegar de nuevo para la sustentación y borrarlo al terminar.

**Listo cuando:** el PDF está entregado y la demo responde desde las dos zonas el día de la sustentación.

Notas de lo construido:
- Costo medido: unos 0,13 US$ por hora encendido (≈ 3,20 US$ al día). La prueba completa costó 2,51 US$ (0,10 US$ en la cuenta del equipo).
- El balanceador solo acepta tráfico de CloudFront (lista de prefijos + encabezado secreto); pedirle directo no responde.
- La dirección `*.cloudfront.net` cambia en cada despliegue, así que la APK se compila de nuevo con `-PapiBaseUrl`. Con un dominio propio y Route 53 dejaría de cambiar (no se hizo).
- En una cuenta nueva el primer ASG fallaba por el rol de servicio de Auto Scaling; `deploy.sh` ahora lo crea antes.

## 7. Riesgos

| Riesgo | Cómo lo bajamos |
|---|---|
| Conflictos de sincronización | UUID del cliente + upsert; el servidor nunca borra lo que mandó el teléfono |
| Fase 3 se alarga | Empezarla pronto; si aprieta el tiempo, primero online y luego offline |
| Diferencias entre diseño y Material 3 | Tema propio en Compose desde la fase 0 con los tokens de `design/README.md` |
| Fechas y zonas horarias | Guardar todo en UTC; convertir solo al mostrar |
| Costo de AWS si se deja encendido | Presupuesto de 15 US$ con avisos al 50 % y 100 %; desplegar solo para la demo y hacer `destroy` |
| Desplegar en la cuenta equivocada | Revisar `aws sts get-caller-identity` antes; `deploy.sh` imprime la cuenta al empezar |

## 8. Preguntas abiertas

1. ~~¿Un solo gimnasio o varios?~~ **Resuelto:** varios, cada uno con su marca y sus socios, en una misma base de datos.
2. ¿Cuántas personas trabajan y para **qué fecha** hay que entregar?
3. ~~¿Quién crea las cuentas de los socios?~~ **Resuelto:** se registran solos con el código del gimnasio.
4. ¿Los **avisos** a socios inactivos son solo un registro, o deben llegar al teléfono (notificaciones push con Firebase)?
5. ~~¿Dónde se va a **desplegar**?~~ **Resuelto:** en AWS con Terraform, para la entrega del curso; Render queda como opción barata.
