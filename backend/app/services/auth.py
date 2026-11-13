import uuid

from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import security
from app.models.user import RefreshToken, Role, User
from app.schemas.auth import TokenPair
from app.services import gyms


class InvalidGymCode(Exception):
    pass


class EmailTaken(Exception):
    pass


def normalize_email(email: str) -> str:
    return email.strip().lower()


async def get_user_by_email(db: AsyncSession, email: str) -> User | None:
    result: User | None = await db.scalar(select(User).where(User.email == normalize_email(email)))
    return result


async def create_user(
    db: AsyncSession,
    *,
    gym_id: uuid.UUID,
    rol: Role,
    nombre: str,
    email: str,
    password: str,
) -> User:
    user = User(
        gym_id=gym_id,
        rol=rol,
        nombre=nombre.strip(),
        email=normalize_email(email),
        password_hash=security.hash_password(password),
    )
    db.add(user)
    try:
        await db.commit()
    except IntegrityError:
        await db.rollback()
        raise EmailTaken from None
    return user


async def register_member(
    db: AsyncSession, *, codigo: str, nombre: str, email: str, password: str
) -> User:
    """Autoinscripción: el socio queda en el gimnasio dueño del código."""
    gym = await gyms.get_by_code(db, codigo)
    if gym is None:
        raise InvalidGymCode
    if await get_user_by_email(db, email) is not None:
        raise EmailTaken
    return await create_user(
        db, gym_id=gym.id, rol=Role.SOCIO, nombre=nombre, email=email, password=password
    )


async def authenticate(db: AsyncSession, email: str, password: str) -> User | None:
    user = await get_user_by_email(db, email)
    ok = security.verify_password(password, user.password_hash if user else None)
    if user is None or not ok or not user.activo:
        return None
    return user


async def issue_tokens(db: AsyncSession, user: User) -> TokenPair:
    raw, token_hash = security.new_refresh_token()
    db.add(
        RefreshToken(
            user_id=user.id,
            token_hash=token_hash,
            expira_en=security.utcnow() + security.REFRESH_TTL,
        )
    )
    await db.commit()
    access = security.create_token(
        user.id, "access", security.ACCESS_TTL, gym=str(user.gym_id), rol=user.rol.value
    )
    return TokenPair(
        access_token=access,
        refresh_token=raw,
        expires_in=int(security.ACCESS_TTL.total_seconds()),
    )


async def _revoke_all(db: AsyncSession, user_id: uuid.UUID) -> None:
    await db.execute(
        update(RefreshToken)
        .where(RefreshToken.user_id == user_id, RefreshToken.revocado_en.is_(None))
        .values(revocado_en=security.utcnow())
    )
    await db.commit()


async def rotate_refresh_token(db: AsyncSession, raw: str) -> TokenPair | None:
    """Cambia el token de refresco por uno nuevo. Cada token sirve una sola vez."""
    row: RefreshToken | None = await db.scalar(
        select(RefreshToken).where(RefreshToken.token_hash == security.hash_refresh_token(raw))
    )
    if row is None:
        return None
    if row.revocado_en is not None:
        # Un token ya usado vuelve a aparecer: pudo ser robado. Se cierran todas las sesiones.
        await _revoke_all(db, row.user_id)
        return None
    if security.as_utc(row.expira_en) <= security.utcnow():
        return None
    user = await db.get(User, row.user_id)
    if user is None or not user.activo:
        return None
    row.revocado_en = security.utcnow()
    return await issue_tokens(db, user)


async def revoke_refresh_token(db: AsyncSession, raw: str) -> None:
    await db.execute(
        update(RefreshToken)
        .where(
            RefreshToken.token_hash == security.hash_refresh_token(raw),
            RefreshToken.revocado_en.is_(None),
        )
        .values(revocado_en=security.utcnow())
    )
    await db.commit()
