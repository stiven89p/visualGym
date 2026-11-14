"""Modelos SQLAlchemy. Importar aquí cada modelo para que Alembic los detecte."""

from app.db.base import Base
from app.models.gym import Gym
from app.models.notices import Notice
from app.models.training import Exercise, MuscleGroup, Plan, PlanAssignment, PlanExercise
from app.models.user import RefreshToken, Role, User
from app.models.workouts import SetLog, WorkoutSession

__all__ = [
    "Base",
    "Exercise",
    "Gym",
    "MuscleGroup",
    "Notice",
    "Plan",
    "PlanAssignment",
    "PlanExercise",
    "RefreshToken",
    "Role",
    "SetLog",
    "User",
    "WorkoutSession",
]
