import uuid

from sqlalchemy import Index, text
from sqlmodel import Field

from app.models.base import AuditRequiredCreatorMixin


class Candidate(AuditRequiredCreatorMixin, table=True):
    __tablename__ = "candidates"
    __table_args__ = (
        Index(
            "uq_candidates_email_lower_job_position",
            text("lower(email)"),
            "job_position_id",
            unique=True,
            postgresql_where=text("deleted_at IS NULL"),
        ),
        Index("ix_candidates_job_position_id", "job_position_id"),
    )

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    full_name: str = Field(max_length=200)
    email: str = Field(max_length=320)
    phone: str | None = Field(default=None, max_length=30)
    cv_file_path: str | None = Field(default=None)
    job_position_id: uuid.UUID = Field(foreign_key="job_positions.id")
