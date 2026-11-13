---
name: new-migration
description: Genera una migración de Alembic en el contenedor a partir de los cambios en los modelos y revisa el archivo resultante.
disable-model-invocation: true
argument-hint: "<descripción corta de la migración>"
---

# new-migration

Genera una migración de Alembic con la descripción `$ARGUMENTS`. Si no se ha dado descripción, pídela antes de continuar.

## Pasos

1. Comprueba que la base de datos está levantada (`docker compose ps`); si no, `docker compose up -d db`.
2. Reconstruye la imagen para que incluya los modelos actuales:
   ```
   docker compose build api
   ```
3. Aplica las migraciones pendientes para que el autogenerado compare contra el esquema al día:
   ```
   docker compose run --rm api alembic upgrade head
   ```
4. Genera la revisión, desde la raíz del repositorio. En PowerShell:
   ```
   docker compose run --rm -v "${PWD}/backend/alembic/versions:/srv/alembic/versions" api alembic revision --autogenerate -m "$ARGUMENTS"
   ```
   (En `cmd` se usa `%cd%` en lugar de `${PWD}`.)
5. Lee el archivo nuevo de `backend/alembic/versions/` y revísalo:
   - Solo contiene los cambios esperados; no hay `drop_table`/`drop_column` inesperados.
   - Los modelos nuevos están importados en `app/models/__init__.py` (si falta el import, Alembic no los ve y la migración sale vacía).
   - Columnas `NOT NULL` añadidas a tablas con datos llevan `server_default` o un paso de relleno.
   - Enums, índices y constraints únicos aparecen tanto en `upgrade()` como en `downgrade()`; los tipos Enum de PostgreSQL se eliminan en el `downgrade`.
   - `downgrade()` deshace exactamente lo que hace `upgrade()`, en orden inverso.
6. Aplica y prueba la reversibilidad:
   ```
   docker compose build api
   docker compose run --rm api alembic upgrade head
   docker compose run --rm api alembic downgrade -1
   docker compose run --rm api alembic upgrade head
   ```
7. Resume en español: nombre del archivo, operaciones que contiene y cualquier ajuste manual hecho.

## Reglas

- Nunca edites una migración ya confirmada en git (un hook lo bloquea): corrige con una migración nueva.
- No hagas commit; deja la migración lista para que el usuario la revise.
