import uuid
from datetime import datetime
from typing import Annotated, Literal

from pydantic import StringConstraints
from sqlmodel import SQLModel

Title = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)
]
Level = Annotated[str, StringConstraints(max_length=50)]
JobStatusName = Literal["open", "closed"]


class JobPositionCreate(SQLModel):
    title: Title
    description: str | None = None
    level: Level | None = None


class JobPositionUpdate(SQLModel):
    title: Title | None = None
    description: str | None = None
    level: Level | None = None
    status: JobStatusName | None = None


class JobPositionPublic(SQLModel):
    id: uuid.UUID
    title: str
    description: str | None
    level: str | None
    status: JobStatusName
    created_at: datetime
    updated_at: datetime


class JobPositionListItem(JobPositionPublic):
    candidate_count: int


class JobPositionsPublic(SQLModel):
    data: list[JobPositionListItem]
    count: int
