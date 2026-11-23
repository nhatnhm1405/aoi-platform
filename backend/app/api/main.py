from fastapi import APIRouter

from app.api.routes import dev_ai, login, private, users, utils
from app.core.config import settings

api_router = APIRouter()
api_router.include_router(login.router)
api_router.include_router(users.router)
api_router.include_router(utils.router)


if settings.FASTAPI_ENV == "development":
    api_router.include_router(private.router)
    # AI voice demo (issue #51): measuring only, never deployed.
    api_router.include_router(dev_ai.router)
