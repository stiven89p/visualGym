import uuid
from datetime import datetime

from sqlalchemy import DateTime, String, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.core.security import utcnow
from app.db.base import Base

DEFAULT_ACCENT = "#C6F24E"


class Gym(Base):
    __tablename__ = "gyms"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    nombre: Mapped[str] = mapped_column(String(120))
    # Código que el gimnasio reparte a sus socios para inscribirse solos. Siempre en mayúsculas.
    codigo: Mapped[str] = mapped_column(String(12), unique=True, index=True)
    logo_url: Mapped[str | None] = mapped_column(String(500))
    color_acento: Mapped[str] = mapped_column(String(7), default=DEFAULT_ACCENT)
    creado_en: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
