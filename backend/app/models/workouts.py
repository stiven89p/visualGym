"""Entrenamientos registrados en el teléfono.

Los ids los genera la app (UUID) al crear la sesión o la serie sin conexión; el servidor
los guarda tal cual, así reenviar lo mismo nunca duplica nada.
"""

import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import DateTime, ForeignKey, Integer, Numeric, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.core.security import utcnow
from app.db.base import Base


class WorkoutSession(Base):
    __tablename__ = "workout_sessions"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True)  # lo pone el cliente
    socio_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    # Plan que siguió. Nulo si ya no existe o no era de su gimnasio.
    plan_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("plans.id", ondelete="SET NULL"), index=True
    )
    iniciada_en: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    terminada_en: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    recibida_en: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class SetLog(Base):
    __tablename__ = "set_logs"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True)  # lo pone el cliente
    session_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("workout_sessions.id", ondelete="CASCADE"), index=True
    )
    # RESTRICT: un ejercicio con series registradas no se puede borrar de la biblioteca.
    exercise_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("exercises.id", ondelete="RESTRICT"), index=True
    )
    n_serie: Mapped[int] = mapped_column(Integer)
    # Nulo = peso corporal.
    peso_kg: Mapped[Decimal | None] = mapped_column(Numeric(6, 2))
    # Repeticiones, o segundos en los ejercicios de tiempo (p. ej. plancha).
    reps: Mapped[int] = mapped_column(Integer)
    hecha_en: Mapped[datetime] = mapped_column(DateTime(timezone=True))
