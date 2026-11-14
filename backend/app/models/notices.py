import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, String, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.core.security import utcnow
from app.db.base import Base

NOTICE_INACTIVITY = "inactividad"


class Notice(Base):
    """Aviso que el gimnasio envió a un socio (por ahora, solo queda registrado)."""

    __tablename__ = "notices"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    gym_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("gyms.id", ondelete="CASCADE"), index=True)
    socio_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    enviado_por: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
    tipo: Mapped[str] = mapped_column(String(30), default=NOTICE_INACTIVITY)
    creado_en: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
