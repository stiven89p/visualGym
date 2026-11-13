import uuid
from typing import Annotated

from pydantic import BaseModel, ConfigDict, EmailStr, Field, StringConstraints

from app.models.user import Role

Password = Annotated[str, Field(min_length=8, max_length=128)]
Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
GymCode = Annotated[str, StringConstraints(strip_whitespace=True, min_length=4, max_length=12)]


class RegisterIn(BaseModel):
    codigo_gimnasio: GymCode
    nombre: Name
    email: EmailStr
    password: Password


class LoginIn(BaseModel):
    email: EmailStr
    password: str = Field(max_length=128)


class RefreshIn(BaseModel):
    refresh_token: str = Field(max_length=200)


class TokenPair(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int


class GymPublic(BaseModel):
    """Lo que se puede ver de un gimnasio sin iniciar sesión: su marca."""

    model_config = ConfigDict(from_attributes=True)

    nombre: str
    logo_url: str | None
    color_acento: str


class GymOut(GymPublic):
    id: uuid.UUID
    codigo: str


class MeOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    nombre: str
    email: str
    rol: Role
    gym: GymPublic
