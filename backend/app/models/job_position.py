import uuid

from sqlmodel import Field

from app.models.base import AuditRequiredCreatorMixin, pg_enum
from app.models.enums import JobStatus


class JobPosition(AuditRequiredCreatorMixin, table=True):
    __tablename__ = "job_positions"

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    title: str = Field(max_length=200)
    description: str | None = Field(default=None)
    level: str | None = Field(default=None, max_length=50)
    status: JobStatus = Field(
        default=JobStatus.open,
        sa_type=pg_enum(JobStatus, "job_status"),
        sa_column_kwargs={"server_default": JobStatus.open.value},
    )
