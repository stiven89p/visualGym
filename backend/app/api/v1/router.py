from fastapi import APIRouter

from app.api.v1 import auth, gyms, health, me, stats, training

api_router = APIRouter()
api_router.include_router(health.router)
api_router.include_router(auth.router)
api_router.include_router(gyms.router)
api_router.include_router(training.router)
api_router.include_router(me.router)
api_router.include_router(stats.router)
