from fastapi import APIRouter

from app.api.routes import auth, dev_ai, users, utils
from app.core.config import settings

api_router = APIRouter()
api_router.include_router(auth.router)
api_router.include_router(users.router)
api_router.include_router(utils.router)


if settings.FASTAPI_ENV == "development":
    # AI voice demo (issue #51): measuring only, never deployed.
    api_router.include_router(dev_ai.router)
