import os

os.environ["GV_DATABASE_URL"] = "sqlite+aiosqlite:///:memory:"
os.environ["GV_ENVIRONMENT"] = "test"

from collections.abc import AsyncIterator  # noqa: E402
from typing import Any  # noqa: E402

import pytest  # noqa: E402
from httpx import ASGITransport, AsyncClient  # noqa: E402
from sqlalchemy import event  # noqa: E402
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine  # noqa: E402
from sqlalchemy.pool import StaticPool  # noqa: E402

from app.db.session import get_db  # noqa: E402
from app.main import app  # noqa: E402
from app.models import Base, Gym, Role, User  # noqa: E402
from app.services import auth, gyms  # noqa: E402

PASSWORD = "secreta123"


@pytest.fixture
async def db() -> AsyncIterator[AsyncSession]:
    """Base SQLite en memoria, nueva en cada test."""
    engine = create_async_engine("sqlite+aiosqlite://", poolclass=StaticPool)

    # SQLite no aplica las claves foráneas si no se le pide; así se parece más a PostgreSQL.
    @event.listens_for(engine.sync_engine, "connect")
    def _foreign_keys(dbapi_connection: Any, _record: Any) -> None:
        dbapi_connection.execute("PRAGMA foreign_keys=ON")

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    maker = async_sessionmaker(engine, expire_on_commit=False)

    async def override() -> AsyncIterator[AsyncSession]:
        async with maker() as session:
            yield session

    app.dependency_overrides[get_db] = override
    async with maker() as session:
        yield session
    app.dependency_overrides.clear()
    await engine.dispose()


@pytest.fixture
async def client(db: AsyncSession) -> AsyncIterator[AsyncClient]:
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        yield c


async def make_gym(db: AsyncSession, nombre: str, codigo: str) -> Gym:
    gym = await gyms.create_gym(db, nombre, codigo)
    await db.commit()
    return gym


async def make_user(db: AsyncSession, gym: Gym, rol: Role, email: str) -> User:
    return await auth.create_user(
        db, gym_id=gym.id, rol=rol, nombre=email.split("@")[0], email=email, password=PASSWORD
    )


@pytest.fixture
async def gym(db: AsyncSession) -> Gym:
    return await make_gym(db, "Gimnasio Demo", "DEMO01")


@pytest.fixture
async def other_gym(db: AsyncSession) -> Gym:
    return await make_gym(db, "Titan Fitness", "TITAN2")


async def login(client: AsyncClient, email: str, password: str = PASSWORD) -> dict[str, str]:
    r = await client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}
