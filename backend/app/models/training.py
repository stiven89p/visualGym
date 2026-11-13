import enum
import uuid
from datetime import date
from decimal import Decimal

from sqlalchemy import Date, Enum, ForeignKey, Integer, Numeric, String, UniqueConstraint, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class MuscleGroup(enum.StrEnum):
    PECHO = "Pecho"
    ESPALDA = "Espalda"
    HOMBRO = "Hombro"
    BRAZOS = "Brazos"
    PIERNAS = "Piernas"
    CORE = "Core"


class Exercise(Base):
    """Ejercicio de la biblioteca de un gimnasio."""

    __tablename__ = "exercises"
    __table_args__ = (UniqueConstraint("gym_id", "nombre"),)

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    gym_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("gyms.id", ondelete="CASCADE"), index=True)
    nombre: Mapped[str] = mapped_column(String(120))
    grupo_muscular: Mapped[MuscleGroup] = mapped_column(
        Enum(
            MuscleGroup,
            native_enum=False,
            length=20,
            values_callable=lambda e: [m.value for m in e],
        )
    )
    equipo: Mapped[str] = mapped_column(String(60))


class Plan(Base):
    """Plan de entrenamiento: se crea una vez y se asigna a varios socios."""

    __tablename__ = "plans"
    __table_args__ = (UniqueConstraint("gym_id", "nombre"),)

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    gym_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("gyms.id", ondelete="CASCADE"), index=True)
    nombre: Mapped[str] = mapped_column(String(120))
    sesiones_por_semana: Mapped[int] = mapped_column(Integer)
    creado_por: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )

    ejercicios: Mapped[list["PlanExercise"]] = relationship(
        order_by="PlanExercise.orden", lazy="selectin", cascade="all, delete-orphan"
    )


class PlanExercise(Base):
    """Fila de un plan: un ejercicio con sus series, repeticiones y peso objetivo."""

    __tablename__ = "plan_exercises"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    plan_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("plans.id", ondelete="CASCADE"), index=True
    )
    exercise_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("exercises.id", ondelete="RESTRICT"), index=True
    )
    orden: Mapped[int] = mapped_column(Integer)
    series: Mapped[int] = mapped_column(Integer)
    # Texto: "10" repeticiones o "45 s" de tiempo.
    reps: Mapped[str] = mapped_column(String(20))
    # Nulo = peso corporal.
    peso_objetivo_kg: Mapped[Decimal | None] = mapped_column(Numeric(6, 2))

    exercise: Mapped[Exercise] = relationship(lazy="joined")


class PlanAssignment(Base):
    """Qué plan tiene (o tuvo) un socio. La fila con `hasta` nulo es la vigente."""

    __tablename__ = "plan_assignments"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    socio_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    plan_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("plans.id", ondelete="CASCADE"), index=True
    )
    desde: Mapped[date] = mapped_column(Date)
    hasta: Mapped[date | None] = mapped_column(Date)
