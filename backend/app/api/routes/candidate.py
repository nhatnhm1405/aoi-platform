import uuid
from collections.abc import Callable, Coroutine
from typing import Annotated, Any

from fastapi import APIRouter, HTTPException, Request, Response, Security
from fastapi.exception_handlers import request_validation_exception_handler
from fastapi.exceptions import RequestValidationError
from fastapi.routing import APIRoute
from fastapi.security import APIKeyHeader
from starlette.concurrency import run_in_threadpool

from app.api.candidate_audio import read_audio
from app.api.deps import CandidateAccessServiceDep, InterviewFlowServiceDep
from app.models import AnswerMode
from app.schemas.candidate_access import CandidateSessionAccess
from app.schemas.interview_flow import (
    InterviewAnswerResult,
    InterviewTurnPublic,
    LiveAnswerRequest,
    TextAnswerRequest,
)


class CandidateRoute(APIRoute):
    def get_route_handler(self) -> Callable[[Request], Coroutine[Any, Any, Response]]:
        handler = super().get_route_handler()

        async def no_store(request: Request) -> Response:
            try:
                response = await handler(request)
            except HTTPException as exc:
                exc.headers = {**(exc.headers or {}), "Cache-Control": "no-store"}
                raise
            except RequestValidationError as exc:
                response = await request_validation_exception_handler(request, exc)
            response.headers["Cache-Control"] = "no-store"
            return response

        return no_store


router = APIRouter(prefix="/candidate", tags=["candidate"], route_class=CandidateRoute)

# The token travels in a header, never in the API URL, so it stays out of logs.
# A missing header is answered by the service with INVALID_TOKEN.
session_token = APIKeyHeader(
    name="X-Session-Token", scheme_name="CandidateSessionToken", auto_error=False
)
SessionToken = Annotated[str | None, Security(session_token)]


@router.get("/session", response_model=CandidateSessionAccess)
def get_candidate_session(
    service: CandidateAccessServiceDep, token: SessionToken, response: Response
) -> CandidateSessionAccess:
    response.headers["Cache-Control"] = "no-store"
    return service.get_session(token)


@router.post("/session/start", response_model=InterviewTurnPublic)
def start_interview(
    service: InterviewFlowServiceDep, token: SessionToken, response: Response
) -> InterviewTurnPublic:
    response.headers["Cache-Control"] = "no-store"
    return service.start(token)


@router.get("/session/current-turn", response_model=InterviewTurnPublic)
def get_current_turn(
    service: InterviewFlowServiceDep, token: SessionToken, response: Response
) -> InterviewTurnPublic:
    response.headers["Cache-Control"] = "no-store"
    return service.current_turn(token)


@router.get(
    "/turns/{turn_id}/audio",
    response_class=Response,
    responses={
        200: {
            "content": {"audio/wav": {"schema": {"type": "string", "format": "binary"}}}
        }
    },
)
def get_question_audio(
    turn_id: uuid.UUID, service: InterviewFlowServiceDep, token: SessionToken
) -> Response:
    audio = service.question_audio(token, turn_id)
    return Response(
        audio.data, media_type=audio.mime_type, headers={"Cache-Control": "no-store"}
    )


@router.post("/turns/{turn_id}/answer/text", response_model=InterviewAnswerResult)
def answer_text(
    turn_id: uuid.UUID,
    body: TextAnswerRequest,
    service: InterviewFlowServiceDep,
    token: SessionToken,
    response: Response,
) -> InterviewAnswerResult:
    response.headers["Cache-Control"] = "no-store"
    return service.record_answer(token, turn_id, body.text, AnswerMode.text)


@router.post("/turns/{turn_id}/answer/live", response_model=InterviewAnswerResult)
def answer_live_text(
    turn_id: uuid.UUID,
    body: LiveAnswerRequest,
    service: InterviewFlowServiceDep,
    token: SessionToken,
    response: Response,
) -> InterviewAnswerResult:
    """Send the final text of the live WebSocket (issue #111) as the answer."""
    response.headers["Cache-Control"] = "no-store"
    return service.record_live(token, turn_id, body.text, body.signature)


@router.post(
    "/turns/{turn_id}/answer/voice",
    response_model=InterviewAnswerResult,
    openapi_extra={
        "requestBody": {
            "required": True,
            "content": {
                "multipart/form-data": {
                    "schema": {
                        "type": "object",
                        "required": ["audio"],
                        "properties": {"audio": {"type": "string", "format": "binary"}},
                    }
                }
            },
        }
    },
)
async def answer_voice(
    turn_id: uuid.UUID,
    request: Request,
    service: InterviewFlowServiceDep,
    token: SessionToken,
    response: Response,
) -> InterviewAnswerResult:
    response.headers["Cache-Control"] = "no-store"
    audio, mime = await read_audio(request)
    return await run_in_threadpool(service.record_voice, token, turn_id, audio, mime)
