"""Dependencias de la API JSON: sesión de base de datos, usuario actual y roles."""

from collections.abc import Callable, Coroutine
from typing import Annotated, Any

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import decode_token
from app.db.session import get_db
from app.models.user import Role, User

Db = Annotated[AsyncSession, Depends(get_db)]

_bearer = HTTPBearer(auto_error=False)


async def get_current_user(
    db: Db, creds: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)]
) -> User:
    user_id = decode_token(creds.credentials, "access") if creds else None
    user = await db.get(User, user_id) if user_id else None
    if user is None or not user.activo:
        raise HTTPException(
            status.HTTP_401_UNAUTHORIZED,
            "Sesión no válida o caducada",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


def require_role(*roles: Role) -> Callable[[User], Coroutine[Any, Any, User]]:
    """Uso: `user: Annotated[User, Depends(require_role(Role.ADMIN))]`."""

    async def checker(user: CurrentUser) -> User:
        if user.rol not in roles:
            raise HTTPException(status.HTTP_403_FORBIDDEN, "No tienes permiso para esto")
        return user

    return checker


Staff = Annotated[User, Depends(require_role(Role.ENTRENADOR, Role.ADMIN))]
Admin = Annotated[User, Depends(require_role(Role.ADMIN))]
