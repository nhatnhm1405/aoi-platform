import uuid
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query

from app.api.deps import InterviewSessionServiceDep, require_role
from app.models import User, UserRole
from app.schemas.interview_session import (
    CriteriaSuggestions,
    SessionCreate,
    SessionCriteriaInput,
    SessionDetail,
    SessionQuestionsInput,
    SessionUpdate,
)

router = APIRouter(prefix="/sessions", tags=["sessions"])
Reader = Annotated[User, Depends(require_role(UserRole.admin, UserRole.hr))]
HR = Annotated[User, Depends(require_role(UserRole.hr))]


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
