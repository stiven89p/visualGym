"""Modelos SQLAlchemy. Importar aquí cada modelo para que Alembic los detecte."""

from app.db.base import Base

__all__ = ["Base"]
