from fastapi import APIRouter

from app.api.v1 import applications, auth, platform, repositories, users

api_router = APIRouter(prefix="/api/v1")
api_router.include_router(auth.router)
api_router.include_router(users.router)
api_router.include_router(platform.router)
api_router.include_router(applications.router)
api_router.include_router(applications.env_router)
api_router.include_router(repositories.router)
api_router.include_router(repositories.webhook_router)
