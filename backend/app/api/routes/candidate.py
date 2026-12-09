from typing import Annotated

from fastapi import APIRouter, Response, Security
from fastapi.security import APIKeyHeader

from app.api.deps import CandidateAccessServiceDep, InterviewFlowServiceDep
from app.schemas.candidate_access import CandidateSessionAccess
from app.schemas.interview_flow import InterviewTurnPublic

router = APIRouter(prefix="/candidate", tags=["candidate"])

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
