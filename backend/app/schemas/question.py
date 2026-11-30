import uuid
from datetime import datetime
from typing import Annotated, Literal, Self

from pydantic import StringConstraints, model_validator
from sqlmodel import Field, SQLModel

Content = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]
Skill = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)
]
DifficultyName = Literal["easy", "medium", "hard"]
QuestionStatusName = Literal["draft", "active", "archived"]
SourceName = Literal["manual", "ai"]


class QuestionSuggestionsCreate(SQLModel):
    model_config = SQLModel.model_config.copy()
    model_config["extra"] = "forbid"

    job_position_id: uuid.UUID
    count: int = Field(default=5, ge=1, le=10)
    skill: Skill | None = None
    difficulty: DifficultyName | None = None
    # Regenerating/replacing drafts belongs to #32.
    replace_drafts: Literal[False] = False


class QuestionCreate(SQLModel):
    model_config = SQLModel.model_config.copy()
    model_config["extra"] = "forbid"

    content: Content
    skill: Skill
    difficulty: DifficultyName
    criteria: str | None = None
    job_position_id: uuid.UUID | None = None
    status: QuestionStatusName = "active"


class QuestionUpdate(SQLModel):
    model_config = SQLModel.model_config.copy()
    model_config["extra"] = "forbid"

    content: Content | None = None
    skill: Skill | None = None
    difficulty: DifficultyName | None = None
    criteria: str | None = None
    job_position_id: uuid.UUID | None = None
    status: QuestionStatusName | None = None

    @model_validator(mode="after")
    def reject_required_nulls(self) -> Self:
        for field in ("content", "skill", "difficulty", "status"):
            if field in self.model_fields_set and getattr(self, field) is None:
                raise ValueError(f"{field} cannot be null")
        return self


class QuestionPublic(SQLModel):
    id: uuid.UUID
    content: str
    skill: str
    difficulty: DifficultyName
    criteria: str | None
    job_position_id: uuid.UUID | None
    source: SourceName
    status: QuestionStatusName
    created_at: datetime
    updated_at: datetime


class QuestionsPublic(SQLModel):
    data: list[QuestionPublic]
    count: int
