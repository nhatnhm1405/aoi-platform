import asyncio
import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

import sentry_sdk
from fastapi import BackgroundTasks, FastAPI, Request
from fastapi.routing import APIRoute
from sqlalchemy import update
from sqlmodel import Session, col
from starlette.middleware.base import RequestResponseEndpoint
from starlette.middleware.cors import CORSMiddleware
from starlette.responses import Response

from app.api.deps import get_ai_service
from app.api.main import api_router
from app.core.config import settings
from app.core.db import engine
from app.core.log_filters import install_log_filters
from app.models import InterviewSession, SessionStatus, get_datetime_utc
from app.repositories.session_lifecycle import complete_overdue
from app.services.evaluation import (
    recover_processing_evaluations,
    run_evaluation,
    run_pending_evaluations,
)

FRONTEND_DIR = Path(__file__).parent / "frontend"

install_log_filters()


def expire_sessions() -> None:
    now = get_datetime_utc()
    with Session(engine) as session:
        complete_overdue(session, now)
        session.exec(
            update(InterviewSession)
            .where(
                col(InterviewSession.status) == SessionStatus.open,
                col(InterviewSession.deleted_at).is_(None),
                col(InterviewSession.available_until).is_not(None),
                col(InterviewSession.available_until) <= now,
            )
            .values(status=SessionStatus.expired, updated_at=now, updated_by=None)
        )
        session.commit()


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    async def sweep() -> None:
        while True:
            try:
                await asyncio.to_thread(expire_sessions)
            except Exception:
                logging.getLogger(__name__).exception("Session expiry sweep failed")
            await asyncio.sleep(settings.SESSION_SWEEP_INTERVAL_SECONDS)

    async def evaluate_pending() -> None:
        while True:
            try:
                await asyncio.to_thread(run_pending_evaluations, get_ai_service())
            except Exception as exc:
                logging.getLogger(__name__).warning(
                    "Evaluation sweep failed error_type=%s", type(exc).__name__
                )
            await asyncio.sleep(settings.SESSION_SWEEP_INTERVAL_SECONDS)

    await asyncio.to_thread(recover_processing_evaluations)
    task = asyncio.create_task(sweep())
    evaluation_task = asyncio.create_task(evaluate_pending())
    try:
        yield
    finally:
        task.cancel()
        evaluation_task.cancel()
        for pending_task in (task, evaluation_task):
            try:
                await pending_task
            except asyncio.CancelledError:
                pass


def custom_generate_unique_id(route: APIRoute) -> str:
    return f"{route.tags[0]}-{route.name}"


if settings.SENTRY_DSN and settings.FASTAPI_ENV != "development":
    sentry_sdk.init(dsn=str(settings.SENTRY_DSN), enable_tracing=True)

app = FastAPI(
    lifespan=lifespan,
    title=settings.PROJECT_NAME,
    openapi_url=f"{settings.API_V1_STR}/openapi.json",
    generate_unique_id_function=custom_generate_unique_id,
)


@app.middleware("http")
async def dispatch_evaluations(
    request: Request, call_next: RequestResponseEndpoint
) -> Response:
    # The exception handler may replace a response (e.g. SESSION_ENDED after a
    # committed completion). Attach jobs here so those responses dispatch too.
    request.state.evaluation_jobs = {}
    response = await call_next(request)
    tasks = BackgroundTasks()
    if response.background is not None:
        tasks.add_task(response.background)
    for (session_id, generation), ai in request.state.evaluation_jobs.items():
        tasks.add_task(run_evaluation, session_id, generation, ai)
    response.background = tasks
    return response


app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.FRONTEND_HOST],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(api_router, prefix=settings.API_V1_STR)
app.frontend("/", directory=FRONTEND_DIR)
