"""Datos de ejemplo para desarrollo.

Dos gimnasios, cada uno con admin, entrenador y socio, una biblioteca de ejercicios
y cuatro planes; el socio de ejemplo queda con el plan "Iniciación".

Uso:  python -m app.seed     (se puede repetir; no duplica nada)
"""

import asyncio
from decimal import Decimal

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.db.session import SessionLocal
from app.models.gym import Gym
from app.models.training import MuscleGroup
from app.models.user import Role, User
from app.services import auth, gyms, training

PASSWORD = "demo1234"

GYMS = [
    ("Gimnasio Demo", "DEMO01", "#C6F24E", "demo"),
    ("Titan Fitness", "TITAN2", "#5CC8FF", "titan"),
]
USERS = [(Role.ADMIN, "Admin"), (Role.ENTRENADOR, "Entrenador"), (Role.SOCIO, "Socio")]

# (nombre, grupo muscular, equipo)
EXERCISES = [
    ("Press de banca", "Pecho", "Barra"),
    ("Flexiones", "Pecho", "Peso corporal"),
    ("Remo con barra", "Espalda", "Barra"),
    ("Jalón al pecho", "Espalda", "Máquina"),
    ("Remo en máquina", "Espalda", "Máquina"),
    ("Peso muerto", "Espalda", "Barra"),
    ("Press militar", "Hombro", "Barra"),
    ("Curl de bíceps", "Brazos", "Mancuernas"),
    ("Fondos en banco", "Brazos", "Peso corporal"),
    ("Sentadilla", "Piernas", "Barra"),
    ("Sentadilla goblet", "Piernas", "Mancuerna"),
    ("Zancadas", "Piernas", "Mancuernas"),
    ("Prensa de piernas", "Piernas", "Máquina"),
    ("Sentadilla libre", "Piernas", "Peso corporal"),
    ("Plancha", "Core", "Peso corporal"),
    ("Elevación de piernas", "Core", "Peso corporal"),
]

# nombre → (sesiones por semana, [(ejercicio, series, reps, peso en kg o None = corporal)])
PLANS: dict[str, tuple[int, list[tuple[str, int, str, int | None]]]] = {
    "Tren superior A": (
        4,
        [
            ("Press de banca", 4, "10", 40),
            ("Remo con barra", 4, "10", 35),
            ("Press militar", 3, "12", 20),
            ("Jalón al pecho", 3, "12", 30),
            ("Curl de bíceps", 3, "12", 10),
            ("Fondos en banco", 3, "15", None),
        ],
    ),
    "Fuerza 5×5": (
        3,
        [
            ("Sentadilla", 5, "5", 60),
            ("Press de banca", 5, "5", 50),
            ("Remo con barra", 5, "5", 45),
            ("Peso muerto", 1, "5", 80),
        ],
    ),
    "Piernas y core": (
        3,
        [
            ("Sentadilla goblet", 4, "12", 16),
            ("Zancadas", 3, "12", 10),
            ("Prensa de piernas", 4, "10", 80),
            ("Plancha", 3, "45 s", None),
            ("Elevación de piernas", 3, "15", None),
        ],
    ),
    "Iniciación": (
        2,
        [
            ("Sentadilla libre", 3, "15", None),
            ("Flexiones", 3, "10", None),
            ("Remo en máquina", 3, "12", 20),
            ("Plancha", 3, "30 s", None),
        ],
    ),
}
MEMBER_PLAN = "Iniciación"


async def _seed_training(db: AsyncSession, gym: Gym, trainer: User, member: User) -> None:
    """Biblioteca, planes y asignación; solo en gimnasios que aún no tienen nada."""
    if not await training.list_exercises(db, gym.id):
        for nombre, grupo, equipo in EXERCISES:
            await training.create_exercise(
                db, gym.id, nombre=nombre, grupo=MuscleGroup(grupo), equipo=equipo
            )
    if await training.list_plans(db, gym.id):
        return

    by_name = {e.nombre: e.id for e in await training.list_exercises(db, gym.id)}
    for nombre, (sesiones, filas) in PLANS.items():
        plan = await training.create_plan(
            db, gym.id, creado_por=trainer.id, nombre=nombre, sesiones_por_semana=sesiones
        )
        for ejercicio, series, reps, peso in filas:
            await training.add_plan_exercise(
                db,
                gym.id,
                plan.id,
                exercise_id=by_name[ejercicio],
                series=series,
                reps=reps,
                peso_objetivo_kg=Decimal(peso) if peso is not None else None,
            )
        if nombre == MEMBER_PLAN:
            await training.assign_plan(db, gym.id, plan.id, member.id)


async def seed() -> None:
    if get_settings().is_production:
        raise SystemExit(
            "El seed crea cuentas con contraseña conocida: no se ejecuta en producción."
        )

    async with SessionLocal() as db:
        for nombre, codigo, color, slug in GYMS:
            gym = await gyms.get_by_code(db, codigo)
            if gym is None:
                gym = await gyms.create_gym(db, nombre, codigo)
                gym.color_acento = color
                await db.commit()
            print(f"\n{gym.nombre}  ·  código {gym.codigo}")

            users: dict[Role, User] = {}
            for rol, etiqueta in USERS:
                email = f"{rol.value}.{slug}@example.com"
                user = await auth.get_user_by_email(db, email)
                if user is None:
                    user = await auth.create_user(
                        db,
                        gym_id=gym.id,
                        rol=rol,
                        nombre=f"{etiqueta} {nombre.split()[0]}",
                        email=email,
                        password=PASSWORD,
                    )
                users[rol] = user
                print(f"  {rol.value:<11} {email}  /  {PASSWORD}")

            await _seed_training(db, gym, users[Role.ENTRENADOR], users[Role.SOCIO])
            print(f"  {len(EXERCISES)} ejercicios y {len(PLANS)} planes de ejemplo")


if __name__ == "__main__":
    asyncio.run(seed())
