import uuid
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query, Response

from app.api.deps import EvaluationServiceDep, InterviewSessionServiceDep, require_role
from app.models import (
    EvaluationStatus,
    HrDecision,
    SessionStatus,
    User,
    UserRole,
)
from app.schemas.evaluation import EvaluationRetryAccepted
from app.schemas.interview_session import (
    CriteriaSuggestions,
    SessionCreate,
    SessionCriteriaInput,
    SessionDetail,
    SessionLink,
    SessionQuestionsInput,
    SessionsPublic,
    SessionUpdate,
)
from app.schemas.session_results import (
    DecisionInput,
    EvaluationReport,
    SessionTranscript,
)

router = APIRouter(prefix="/sessions", tags=["sessions"])
Reader = Annotated[User, Depends(require_role(UserRole.admin, UserRole.hr))]
HR = Annotated[User, Depends(require_role(UserRole.hr))]


@router.get("/", response_model=SessionsPublic)
def list_sessions(
    service: InterviewSessionServiceDep,
    _reader: Reader,
    skip: Annotated[int, Query(ge=0)] = 0,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    status: SessionStatus | None = None,
    job_position_id: uuid.UUID | None = None,
    candidate_id: uuid.UUID | None = None,
    hr_decision: HrDecision | None = None,
    evaluation_status: EvaluationStatus | None = None,
) -> SessionsPublic:
    return service.list_page(
        skip=skip,
        limit=limit,
        status=status,
        job_position_id=job_position_id,
        candidate_id=candidate_id,
        hr_decision=hr_decision,
        evaluation_status=evaluation_status,
    )


@router.post("/{session_id}/open", response_model=SessionLink)
def open_session(
    session_id: uuid.UUID,
    service: InterviewSessionServiceDep,
    hr: HR,
    response: Response,
) -> SessionLink:
    response.headers["Cache-Control"] = "no-store"
    return service.open_session(session_id, hr.id)


@router.post("/{session_id}/cancel", response_model=SessionDetail)
def cancel_session(
    session_id: uuid.UUID, service: InterviewSessionServiceDep, hr: HR
) -> SessionDetail:
    return service.cancel_session(session_id, hr.id)


@router.post("/{session_id}/link", response_model=SessionLink)
def reissue_link(
    session_id: uuid.UUID,
    service: InterviewSessionServiceDep,
    hr: HR,
    response: Response,
) -> SessionLink:
    response.headers["Cache-Control"] = "no-store"
    return service.reissue_link(session_id, hr.id)


@router.post("/", response_model=SessionDetail, status_code=201)
def create_session(
    service: InterviewSessionServiceDep, hr: HR, body: SessionCreate
) -> SessionDetail:
    return service.create(body, hr.id)


@router.get("/{session_id}", response_model=SessionDetail)
def get_session(
    session_id: uuid.UUID, service: InterviewSessionServiceDep, _reader: Reader
) -> SessionDetail:
    return service.get(session_id)


@router.patch("/{session_id}", response_model=SessionDetail)
def update_session(
    session_id: uuid.UUID,
    service: InterviewSessionServiceDep,
    hr: HR,
    body: SessionUpdate,
) -> SessionDetail:
    return service.update(session_id, body, hr.id)


@router.put("/{session_id}/questions", response_model=SessionDetail)
def set_session_questions(
    session_id: uuid.UUID,
    service: InterviewSessionServiceDep,
    hr: HR,
    body: SessionQuestionsInput,
) -> SessionDetail:
    return service.set_questions(session_id, body, hr.id)


@router.put("/{session_id}/criteria", response_model=SessionDetail)
def set_session_criteria(
    session_id: uuid.UUID,
    service: InterviewSessionServiceDep,
    hr: HR,
    body: SessionCriteriaInput,
) -> SessionDetail:
    return service.set_criteria(session_id, body, hr.id)


@router.post("/{session_id}/criteria/suggestions", response_model=CriteriaSuggestions)
def suggest_session_criteria(
    session_id: uuid.UUID,
    service: InterviewSessionServiceDep,
    _hr: HR,
    _source: Annotated[Literal["questions"], Query(alias="source")] = "questions",
) -> CriteriaSuggestions:
    return service.suggest_criteria(session_id)


@router.get("/{session_id}/transcript")
def get_transcript(
    session_id: uuid.UUID, service: InterviewSessionServiceDep, _reader: Reader
) -> SessionTranscript:
    return service.transcript(session_id)


@router.get("/{session_id}/evaluation")
def get_evaluation(
    session_id: uuid.UUID, service: InterviewSessionServiceDep, _reader: Reader
) -> EvaluationReport:
    return service.evaluation(session_id)


@router.put("/{session_id}/decision")
def set_decision(
    session_id: uuid.UUID,
    service: InterviewSessionServiceDep,
    hr: HR,
    body: DecisionInput,
) -> SessionDetail:
    return service.decide(session_id, body, hr.id)


@router.post(
    "/{session_id}/evaluation/retry",
    status_code=202,
    response_model=EvaluationRetryAccepted,
)
def retry_evaluation(
    session_id: uuid.UUID, service: EvaluationServiceDep, hr: HR
) -> EvaluationRetryAccepted:
    service.retry(session_id, hr.id)
    return EvaluationRetryAccepted()
