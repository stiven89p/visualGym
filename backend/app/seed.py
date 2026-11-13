"""Datos de ejemplo para desarrollo: dos gimnasios con admin, entrenador y socio.

Uso:  python -m app.seed     (se puede repetir; no duplica nada)
"""

import asyncio

from app.core.config import get_settings
from app.db.session import SessionLocal
from app.models.user import Role
from app.services import auth, gyms

PASSWORD = "demo1234"

GYMS = [
    ("Gimnasio Demo", "DEMO01", "#C6F24E", "demo"),
    ("Titan Fitness", "TITAN2", "#5CC8FF", "titan"),
]
USERS = [(Role.ADMIN, "Admin"), (Role.ENTRENADOR, "Entrenador"), (Role.SOCIO, "Socio")]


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
            for rol, etiqueta in USERS:
                email = f"{rol.value}.{slug}@example.com"
                if await auth.get_user_by_email(db, email) is None:
                    await auth.create_user(
                        db,
                        gym_id=gym.id,
                        rol=rol,
                        nombre=f"{etiqueta} {nombre.split()[0]}",
                        email=email,
                        password=PASSWORD,
                    )
                print(f"  {rol.value:<11} {email}  /  {PASSWORD}")


if __name__ == "__main__":
    asyncio.run(seed())
