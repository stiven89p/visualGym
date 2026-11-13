import secrets

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.gym import Gym

# Sin 0/O ni 1/I/L: el código se dicta o se copia a mano.
CODE_ALPHABET = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"
CODE_LENGTH = 6


def normalize_code(code: str) -> str:
    return code.strip().upper()


async def get_by_code(db: AsyncSession, code: str) -> Gym | None:
    result: Gym | None = await db.scalar(select(Gym).where(Gym.codigo == normalize_code(code)))
    return result


async def generate_code(db: AsyncSession) -> str:
    while True:
        code = "".join(secrets.choice(CODE_ALPHABET) for _ in range(CODE_LENGTH))
        if await get_by_code(db, code) is None:
            return code


async def create_gym(db: AsyncSession, nombre: str, codigo: str | None = None) -> Gym:
    gym = Gym(nombre=nombre, codigo=normalize_code(codigo) if codigo else await generate_code(db))
    db.add(gym)
    await db.flush()
    return gym
