import uuid
from datetime import datetime
from typing import Annotated, Literal, Self

from pydantic import EmailStr, StringConstraints, model_validator
from sqlmodel import Field, SQLModel

CandidateStatus = Literal[
    "new", "interviewing", "awaiting_decision", "passed", "failed"
]
SessionStatusName = Literal[
    "draft", "open", "in_progress", "completed", "cancelled", "expired"
]
FullName = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)
]
Phone = Annotated[str, StringConstraints(strip_whitespace=True, max_length=30)]


class CandidateCreate(SQLModel):
    full_name: FullName
    email: EmailStr = Field(max_length=320)
    phone: Phone | None = None
    job_position_id: uuid.UUID


class CandidateUpdate(SQLModel):
    full_name: FullName | None = None
    email: EmailStr | None = Field(default=None, max_length=320)
    phone: Phone | None = None
    job_position_id: uuid.UUID | None = None

    @model_validator(mode="after")
    def reject_required_nulls(self) -> Self:
        for field in ("full_name", "email", "job_position_id"):
            if field in self.model_fields_set and getattr(self, field) is None:
                raise ValueError(f"{field} cannot be null")
        return self


class CandidatePublic(SQLModel):
    id: uuid.UUID
    full_name: str
    email: str
    phone: str | None
    job_position_id: uuid.UUID
    job_position_title: str
    status: CandidateStatus
    has_cv: bool
    created_at: datetime
    updated_at: datetime


class CandidateSessionPublic(SQLModel):
    id: uuid.UUID
    status: SessionStatusName
    hr_decision: Literal["pending", "pass", "fail"]
    created_at: datetime
    completed_at: datetime | None


class CandidateDetail(CandidatePublic):
    sessions: list[CandidateSessionPublic]


class CandidatesPublic(SQLModel):
    data: list[CandidatePublic]
    count: int
