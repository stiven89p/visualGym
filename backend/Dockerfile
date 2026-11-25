FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_DISABLE_PIP_VERSION_CHECK=1
WORKDIR /srv

COPY pyproject.toml ./
COPY app ./app
RUN pip install --no-cache-dir .

COPY alembic.ini ./
COPY alembic ./alembic

# La API no corre como root. La carpeta de logos se crea aquí con su dueño para que un volumen
# (Docker) o un disco (Render) montado encima herede los permisos.
RUN useradd --system --uid 10001 --no-create-home --shell /usr/sbin/nologin gymvisual \
    && mkdir -p /srv/media \
    && chown gymvisual:gymvisual /srv/media
USER gymvisual

ENV GV_MEDIA_DIR=/srv/media PORT=8000
EXPOSE 8000

# Aplica migraciones pendientes y arranca la API en el puerto que da la plataforma ($PORT).
# --proxy-headers: detrás del proxy HTTPS (Render) las URL generadas salen con https://.
# --forwarded-allow-ips: el proxy de Render no tiene IP fija; en local no hay proxy y no afecta.
CMD ["sh", "-c", "alembic upgrade head && exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT} --proxy-headers --forwarded-allow-ips='*'"]
