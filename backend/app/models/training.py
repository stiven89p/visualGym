import enum
import uuid
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    Date,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Uuid,
    text,
)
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
    __table_args__ = (
        # El nombre es único entre los ejercicios en uso; uno borrado deja libre su nombre.
        Index(
            "uq_exercises_gym_id_nombre_vigente",
            "gym_id",
            "nombre",
            unique=True,
            postgresql_where=text("archivado_en IS NULL"),
            sqlite_where=text("archivado_en IS NULL"),
        ),
    )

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
    # Borrar un ejercicio lo archiva: sale de la biblioteca, pero las series que los socios
    # registraron (o aún tienen sin enviar en el teléfono) siguen siendo válidas.
    archivado_en: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class Plan(Base):
    """Plan de entrenamiento: se crea una vez y se asigna a varios socios."""

    __tablename__ = "plans"
    __table_args__ = (
        # El nombre es único entre los planes en uso; uno archivado deja libre su nombre.
        Index(
            "uq_plans_gym_id_nombre_vigente",
            "gym_id",
            "nombre",
            unique=True,
            postgresql_where=text("archivado_en IS NULL"),
            sqlite_where=text("archivado_en IS NULL"),
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    gym_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("gyms.id", ondelete="CASCADE"), index=True)
    nombre: Mapped[str] = mapped_column(String(120))
    sesiones_por_semana: Mapped[int] = mapped_column(Integer)
    creado_por: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
    # Un plan que algún socio tuvo no se borra: se archiva para conservar su historial.
    archivado_en: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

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
    __table_args__ = (
        # Como mucho un plan vigente por socio, aunque lleguen dos asignaciones a la vez.
        Index(
            "uq_plan_assignments_socio_id_vigente",
            "socio_id",
            unique=True,
            postgresql_where=text("hasta IS NULL"),
            sqlite_where=text("hasta IS NULL"),
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    socio_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    plan_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("plans.id", ondelete="RESTRICT"), index=True
    )
    desde: Mapped[date] = mapped_column(Date)
    hasta: Mapped[date | None] = mapped_column(Date)
