from datetime import datetime
from enum import StrEnum

from sqlmodel import SQLModel


class AccessState(StrEnum):
    not_yet_open = "not_yet_open"
    ready = "ready"
    in_progress = "in_progress"
    completed = "completed"
    expired = "expired"
    cancelled = "cancelled"


class CandidateIdentity(SQLModel):
    full_name: str
    email: str


class CandidatePosition(SQLModel):
    title: str


class CandidateProgress(SQLModel):
    answered_base: int
    question_count: int


class CandidateSessionAccess(SQLModel):
    """API spec 4.1. Only what the candidate may see: no IDs, no HR data."""

    access_state: AccessState
    server_time: datetime
    available_from: datetime | None = None
    available_until: datetime | None = None
    candidate: CandidateIdentity | None = None
    job_position: CandidatePosition | None = None
    duration_minutes: int | None = None
    question_count: int | None = None
    require_camera: bool | None = None
    started_at: datetime | None = None
    ends_at: datetime | None = None
    remaining_seconds: int | None = None
    progress: CandidateProgress | None = None
