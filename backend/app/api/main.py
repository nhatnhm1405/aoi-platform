from fastapi import APIRouter

from app.api.routes import (
    auth,
    candidate,
    candidates,
    dashboard,
    dev_ai,
    dev_live_stt,
    job_positions,
    questions,
    sessions,
    users,
    utils,
)
from app.core.config import settings

api_router = APIRouter()
api_router.include_router(auth.router)
api_router.include_router(users.router)
api_router.include_router(job_positions.router)
api_router.include_router(candidates.router)
api_router.include_router(dashboard.router)
api_router.include_router(questions.router)
api_router.include_router(sessions.router)
api_router.include_router(candidate.router)
api_router.include_router(utils.router)


if settings.FASTAPI_ENV == "development":
    # AI voice demo (issue #51): measuring only, never deployed.
    api_router.include_router(dev_ai.router)
    # Live transcript next to Gemini STT (issue #85): measuring only.
    api_router.include_router(dev_live_stt.router)
