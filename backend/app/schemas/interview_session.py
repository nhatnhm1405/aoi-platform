import uuid
from datetime import datetime
from decimal import Decimal
from typing import Annotated, Self

from pydantic import AwareDatetime, Field, StringConstraints, model_validator
from sqlmodel import SQLModel

from app.models.enums import (
    EvaluationStatus,
    HrDecision,
    QuestionDifficulty,
    SessionStatus,
)

PositiveInt = Annotated[int, Field(gt=0, le=2_147_483_647, strict=True)]
CriterionName = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)
]


class SessionInput(SQLModel):
    model_config = SQLModel.model_config.copy()
    model_config["extra"] = "forbid"


class SessionCreate(SessionInput):
    candidate_id: uuid.UUID
    question_count: PositiveInt
    duration_minutes: PositiveInt
    available_from: AwareDatetime | None = None
    available_until: AwareDatetime | None = None
    require_camera: bool = False

    @model_validator(mode="after")
    def check_range(self) -> Self:
        if (
            self.available_from is not None
            and self.available_until is not None
            and self.available_until <= self.available_from
        ):
            raise ValueError("Available until must be after available from")
        return self


class SessionUpdate(SessionInput):
    question_count: PositiveInt | None = None
    duration_minutes: PositiveInt | None = None
    available_from: AwareDatetime | None = None
    available_until: AwareDatetime | None = None
    require_camera: bool | None = None

    @model_validator(mode="after")
    def reject_required_nulls(self) -> Self:
        for name in ("question_count", "duration_minutes", "require_camera"):
            if name in self.model_fields_set and getattr(self, name) is None:
                raise ValueError(f"{name} cannot be null")
        return self


class SessionQuestionsInput(SessionInput):
    question_ids: list[uuid.UUID]

    @model_validator(mode="after")
    def unique_questions(self) -> Self:
        if len(self.question_ids) != len(set(self.question_ids)):
            raise ValueError("Question IDs must be unique")
        return self


class CriterionInput(SessionInput):
    name: CriterionName
    description: str | None = None
    weight_percent: Decimal = Field(gt=0, le=100, max_digits=5, decimal_places=2)


class SessionCriteriaInput(SessionInput):
    items: list[CriterionInput]

    @model_validator(mode="after")
    def unique_names(self) -> Self:
        names = [item.name for item in self.items]
        if len(names) != len(set(names)):
            raise ValueError("Criterion names must be unique")
        return self


class CriterionSuggestion(SQLModel):
    name: str
    description: str | None = None
    weight_percent: float


class CriteriaSuggestions(SQLModel):
    items: list[CriterionSuggestion]


class SessionCriterionPublic(CriterionSuggestion):
    id: uuid.UUID


class SessionQuestionPublic(SQLModel):
    question_id: uuid.UUID
    order_no: int
    content: str
    skill: str
    difficulty: QuestionDifficulty


class SessionCandidatePublic(SQLModel):
    id: uuid.UUID
    full_name: str
    email: str


class SessionPositionPublic(SQLModel):
    id: uuid.UUID
    title: str


class SessionProgress(SQLModel):
    answered_base: int
    question_count: int
    answered_total: int


class SessionDetail(SQLModel):
    id: uuid.UUID
    status: SessionStatus
    candidate: SessionCandidatePublic
    job_position: SessionPositionPublic
    question_count: int
    duration_minutes: int
    available_from: datetime | None
    available_until: datetime | None
    require_camera: bool
    started_at: datetime | None
    completed_at: datetime | None
    created_at: datetime
    updated_at: datetime
    questions: list[SessionQuestionPublic]
    criteria: list[SessionCriterionPublic]
    weight_total: float
    has_link: bool
    ends_at: datetime | None
    progress: SessionProgress
    end_reason: str | None
    evaluation_status: EvaluationStatus | None
    hr_decision: HrDecision
    hr_note: str | None
    decided_by: uuid.UUID | None
    decided_by_name: str | None = None
    decided_at: datetime | None


class SessionLink(SQLModel):
    join_url: str
    session: SessionDetail


class SessionListItem(SQLModel):
    """Short form of a session for `GET /sessions` (API spec 3.6)."""

    id: uuid.UUID
    status: SessionStatus
    candidate: SessionCandidatePublic
    job_position: SessionPositionPublic
    progress: SessionProgress
    evaluation_status: EvaluationStatus | None
    hr_decision: HrDecision
    started_at: datetime | None
    ends_at: datetime | None
    created_at: datetime


class SessionsPublic(SQLModel):
    data: list[SessionListItem]
    count: int
