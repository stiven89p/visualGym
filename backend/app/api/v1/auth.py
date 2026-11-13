from fastapi import APIRouter, HTTPException, Response, status

from app.core.deps import CurrentUser, Db
from app.schemas.auth import LoginIn, MeOut, RefreshIn, RegisterIn, TokenPair
from app.services import auth

router = APIRouter(tags=["auth"])


@router.post("/auth/register", response_model=TokenPair, status_code=status.HTTP_201_CREATED)
async def register(data: RegisterIn, db: Db) -> TokenPair:
    """Autoinscripción de un socio con el código de su gimnasio."""
    try:
        user = await auth.register_member(
            db,
            codigo=data.codigo_gimnasio,
            nombre=data.nombre,
            email=data.email,
            password=data.password,
        )
    except auth.InvalidGymCode:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Código de gimnasio no válido") from None
    except auth.EmailTaken:
        raise HTTPException(
            status.HTTP_409_CONFLICT, "Ya existe una cuenta con ese correo"
        ) from None
    return await auth.issue_tokens(db, user)


@router.post("/auth/login", response_model=TokenPair)
async def login(data: LoginIn, db: Db) -> TokenPair:
    user = await auth.authenticate(db, data.email, data.password)
    if user is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Correo o contraseña incorrectos")
    return await auth.issue_tokens(db, user)


@router.post("/auth/refresh", response_model=TokenPair)
async def refresh(data: RefreshIn, db: Db) -> TokenPair:
    pair = await auth.rotate_refresh_token(db, data.refresh_token)
    if pair is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Sesión caducada, vuelve a entrar")
    return pair


@router.post("/auth/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(data: RefreshIn, db: Db) -> Response:
    await auth.revoke_refresh_token(db, data.refresh_token)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/me", response_model=MeOut)
async def me(user: CurrentUser) -> MeOut:
    return MeOut.model_validate(user)
