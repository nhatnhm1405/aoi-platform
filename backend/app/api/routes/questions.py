import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response

from app.api.deps import AIServiceDep, QuestionServiceDep, require_role
from app.models import (
    QuestionDifficulty,
    QuestionSource,
    QuestionStatus,
    User,
    UserRole,
)
from app.repositories.question import QuestionFilters
from app.schemas.question import (
    QuestionCreate,
    QuestionPublic,
    QuestionsPublic,
    QuestionSuggestionsCreate,
    QuestionUpdate,
)

router = APIRouter(prefix="/questions", tags=["questions"])
Reader = Annotated[User, Depends(require_role(UserRole.admin, UserRole.hr))]
HR = Annotated[User, Depends(require_role(UserRole.hr))]


@router.get("/", response_model=QuestionsPublic)
def list_questions(
    service: QuestionServiceDep,
    _reader: Reader,
    skip: Annotated[int, Query(ge=0)] = 0,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    job_position_id: uuid.UUID | None = None,
    shared: bool | None = None,
    skill: Annotated[str | None, Query(max_length=100)] = None,
    difficulty: QuestionDifficulty | None = None,
    status: QuestionStatus | None = None,
    source: QuestionSource | None = None,
    q: Annotated[str | None, Query(max_length=200)] = None,
) -> QuestionsPublic:
    return service.list_page(
        skip=skip,
        limit=limit,
        filters=QuestionFilters(
            job_position_id=job_position_id,
            shared=shared,
            skill=skill,
            difficulty=difficulty,
            status=status,
            source=source,
            q=q,
        ),
    )


@router.post("/", response_model=QuestionPublic, status_code=201)
def create_question(
    service: QuestionServiceDep, hr: HR, body: QuestionCreate
) -> QuestionPublic:
    return QuestionPublic.model_validate(service.create(body, hr.id))


@router.post("/ai-suggestions", response_model=list[QuestionPublic], status_code=201)
def suggest_questions(
    service: QuestionServiceDep,
    hr: HR,
    ai: AIServiceDep,
    body: QuestionSuggestionsCreate,
) -> list[QuestionPublic]:
    return [
        QuestionPublic.model_validate(question)
        for question in service.suggest(body, hr.id, ai)
    ]


@router.post("/{question_id}/approve", response_model=QuestionPublic)
def approve_question(
    question_id: uuid.UUID, service: QuestionServiceDep, hr: HR
) -> QuestionPublic:
    return QuestionPublic.model_validate(service.approve(question_id, hr.id))


@router.get("/{question_id}", response_model=QuestionPublic)
def get_question(
    question_id: uuid.UUID, service: QuestionServiceDep, _reader: Reader
) -> QuestionPublic:
    return QuestionPublic.model_validate(service.get(question_id))


@router.patch("/{question_id}", response_model=QuestionPublic)
def update_question(
    question_id: uuid.UUID, service: QuestionServiceDep, hr: HR, body: QuestionUpdate
) -> QuestionPublic:
    return QuestionPublic.model_validate(service.update(question_id, body, hr.id))


@router.delete("/{question_id}", status_code=204)
def delete_question(
    question_id: uuid.UUID, service: QuestionServiceDep, hr: HR
) -> Response:
    service.delete(question_id, hr.id)
    return Response(status_code=204)
