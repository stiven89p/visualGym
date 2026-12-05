# Manual de GYMVISUAL

GYMVISUAL tiene tres partes: la **app Android** para los socios, el **panel web** para entrenadores
y administradores, y un servidor (la API) que guarda los datos de todos.

- [1. Instalación](#1-instalación)
- [2. Uso para socios (app)](#2-socios-la-app)
- [3. Uso para entrenadores (panel)](#3-entrenadores-el-panel)
- [4. Uso para administradores (panel)](#4-administradores-el-panel)

---

## 1. Instalación

### 1.1 Servidor y panel en un ordenador (desarrollo)

Hace falta [Docker Desktop](https://www.docker.com/products/docker-desktop/) abierto. Desde la carpeta
del proyecto:

```
docker compose up -d --build
docker compose exec api python -m app.seed
```

El primer comando levanta el servidor y la base de datos; el segundo carga datos de ejemplo.

- Panel: http://localhost:8000/panel/
- Comprobar que funciona: http://localhost:8000/api/v1/health

**Cuentas de ejemplo** (contraseña de todas: `demo1234`):

| Gimnasio | Código para socios | Administrador | Entrenador | Socio |
|---|---|---|---|---|
| Gimnasio Demo | `DEMO01` | `admin.demo@example.com` | `entrenador.demo@example.com` | `socio.demo@example.com` |
| Titan Fitness | `TITAN2` | `admin.titan@example.com` | `entrenador.titan@example.com` | `socio.titan@example.com` |

Para publicarlo en Internet con HTTPS, ver [DESPLIEGUE.md](DESPLIEGUE.md).

### 1.2 App en un teléfono Android

La app funciona en Android 8.0 o superior.

1. Copia el archivo `android/app/build/outputs/apk/release/app-release.apk` al teléfono (por cable
   USB, correo o una carpeta compartida).
2. En el teléfono, abre el archivo desde **Archivos** o **Descargas**.
3. Android avisa de que la app no viene de Play Store. Pulsa **Ajustes** y activa **Permitir de esta
   fuente** para la app con la que abriste el archivo (según el teléfono: *Instalar apps
   desconocidas* u *Orígenes desconocidos*). Vuelve atrás y pulsa **Instalar**.
4. Cuando termine, puedes desactivar otra vez ese permiso.

Si Play Protect muestra un aviso, elige **Instalar de todas formas**: es normal en apps que no se
han publicado en la tienda.

La app tiene que poder llegar al servidor. Con el servidor publicado en Internet funciona en
cualquier red. Con el servidor en un ordenador, conecta el teléfono por USB y ejecuta
`adb reverse tcp:8000 tcp:8000` (detalles en el [README](../README.md#conectar-la-app-con-la-api)).

---

## 2. Socios: la app

### Inscribirse

1. Abre la app y pulsa **Tengo un código de mi gimnasio**.
2. Escribe el código que te dio el gimnasio (por ejemplo `DEMO01`). La app te muestra el nombre y el
   logo del gimnasio para que confirmes que es el tuyo.
3. Completa tu nombre, correo y una contraseña de al menos 8 caracteres.

La próxima vez entra con tu correo y contraseña.

### Entrenar

- La pantalla **Hoy** muestra la rutina que te asignó tu entrenador y cuántas sesiones llevas esta
  semana.
- Pulsa **Empezar rutina** y, en cada ejercicio, apunta el peso y las repeticiones de cada serie.
  La app te recuerda lo que hiciste la última vez.
- Al terminar, pulsa **Terminar rutina**.

**No necesitas conexión para entrenar.** Todo se guarda en el teléfono y se envía solo al servidor
cuando vuelve a haber Internet. No se pierde ni se duplica nada aunque la conexión se corte a mitad.

### Ver tu progreso

La pantalla **Progreso** muestra las sesiones del mes, tu constancia (adherencia) frente a lo que
pide tu plan, la asistencia de las últimas semanas y cómo ha subido tu mejor peso en cada ejercicio.

Si no tienes plan todavía, pide a tu entrenador que te asigne uno.

---

## 3. Entrenadores: el panel

Entra en el panel con tu correo y contraseña. En el menú de la izquierda tienes:

### Ejercicios

La biblioteca de ejercicios del gimnasio.

- **+ Nuevo ejercicio**: nombre, grupo muscular y equipo (barra, mancuernas, peso corporal…).
- Filtra por grupo muscular con los botones de arriba o busca por nombre.
- Para meter varios ejercicios en un plan de una vez, márcalos con **+** y elige el plan en la barra
  de abajo.

### Planes de entrenamiento

- **+ Nuevo plan**: nombre y sesiones por semana.
- En el plan elegido, **Agregar ejercicio** con sus series, repeticiones y peso objetivo (vacío =
  peso corporal). Cada fila se puede cambiar y **Guardar**, o quitar con la ✕.
- Un plan se puede asignar a muchos socios. No se puede borrar mientras alguien lo tenga.

### Mis socios: asignar planes y ver la adherencia

- La lista muestra cada socio con su plan, la fecha de su última sesión y su **adherencia**: el
  porcentaje de sesiones que hizo de las que pide su plan (las últimas 4 semanas). La barra se pone
  naranja por debajo del 70 %.
- Filtros: **Adherencia baja** y **Sin plan**, para ver rápido a quién hay que atender.
- Pulsa un socio para ver su plan y, abajo, **Asignar plan** o **Cambiar plan**. El socio lo verá la
  próxima vez que abra la app.

### Reporte de un socio

Desde el detalle del socio, **Ver reporte** abre su página propia:

- **Indicadores**: adherencia (anillo), días entrenados este mes frente a la meta del plan y cuándo
  vino por última vez.
- **Asistencia**: barras con los días entrenados de cada una de las últimas 8 semanas; la línea
  discontinua es la meta semanal del plan.
- **Progreso por ejercicio**: una gráfica por ejercicio con el mejor peso de cada semana, y cuánto
  subió o bajó.
- **Últimas sesiones**: las 10 más recientes, con duración y número de series.
- Ahí mismo se puede cambiar el plan. La página se puede imprimir desde el navegador.

Los socios aparecen solos cuando se inscriben con el código de tu gimnasio, que está abajo a la
izquierda del panel.

---

## 4. Administradores: el panel

El administrador tiene todo lo del entrenador y, además:

### Resumen

La página de inicio: socios activos, cuántos entrenaron hoy, la adherencia media del gimnasio, la
asistencia de los últimos 7 días y la lista de **socios sin asistir** (más de 10 días sin entrenar).

### Socios

La tabla de todos los socios con su entrenador, plan, adherencia y estado (activo, sin asistir, sin
plan). Se puede buscar y filtrar por estado. Pulsa un nombre para abrir su **reporte**, donde el
administrador además puede:

- **Asignar entrenador** al socio.
- **Desactivar** al socio (por ejemplo, si dejó el gimnasio): ya no puede entrar a la app y deja de
  contar en listas y resumen. No se borra nada. Los desactivados aparecen en el filtro
  **Inactivos**, y desde su reporte se pueden **Reactivar** con todo su historial.

### Avisos

En **Resumen** o en **Socios → Sin asistir**, el botón **Enviar aviso** deja registrado un aviso de
inactividad para ese socio. Mientras el aviso es reciente, el botón aparece como **Aviso enviado**
para no repetirlo.

### Marca de la app

Cambia lo que ven tus socios en su app:

- **Nombre del gimnasio**.
- **Logo**: PNG, JPEG o WebP, cuadrado. Si lo quitas, se muestran las iniciales.
- **Color principal**: elige uno de la lista o escribe su código (`#RRGGBB`). Si el color se ve poco
  sobre el fondo oscuro, el panel te avisa.

La vista previa de la derecha muestra cómo quedará. Pulsa **Guardar cambios**; los socios lo verán
la próxima vez que abran la app.

El **código para socios** aparece en esta página y abajo a la izquierda del panel. Compártelo con
quien se inscriba; no se puede cambiar.
