from fastapi import APIRouter, HTTPException, status

from app.core.deps import Db, Staff
from app.schemas.auth import GymOut, GymPublic
from app.services import gyms

router = APIRouter(tags=["gimnasio"])


@router.get("/gyms/by-code/{codigo}", response_model=GymPublic)
async def gym_by_code(codigo: str, db: Db) -> GymPublic:
    """Marca del gimnasio a partir de su código. La app la usa en la pantalla de registro."""
    gym = await gyms.get_by_code(db, codigo)
    if gym is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Código de gimnasio no válido")
    return GymPublic.model_validate(gym)


@router.get("/gym", response_model=GymOut)
async def my_gym(user: Staff) -> GymOut:
    """El gimnasio del entrenador o administrador, con el código para repartir a los socios."""
    return GymOut.model_validate(user.gym)
