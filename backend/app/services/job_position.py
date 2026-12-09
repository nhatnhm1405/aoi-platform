import uuid

from fastapi import status

from app.core.errors import AppError, ErrorCode, not_found
from app.models import JobPosition, JobStatus, get_datetime_utc
from app.repositories.job_position import JobPositionRepository
from app.schemas.job_position import (
    JobPositionCreate,
    JobPositionListItem,
    JobPositionsPublic,
    JobPositionUpdate,
)


class JobPositionService:
    def __init__(self, repository: JobPositionRepository) -> None:
        self.repository = repository

    def get(self, position_id: uuid.UUID, *, lock: bool = False) -> JobPosition:
        position = self.repository.get(position_id, lock=lock)
        if position is None:
            raise not_found("Job position")
        return position

    def list_page(
        self, *, skip: int, limit: int, status: JobStatus | None, q: str | None
    ) -> JobPositionsPublic:
        rows, count = self.repository.list_page(
            skip=skip, limit=limit, status=status, q=q
        )
        return JobPositionsPublic(
            data=[
                JobPositionListItem(
                    **position.model_dump(), candidate_count=candidate_count
                )
                for position, candidate_count in rows
            ],
            count=count,
        )

    def create(self, data: JobPositionCreate, user_id: uuid.UUID) -> JobPosition:
        return self.repository.save(
            JobPosition(**data.model_dump(), created_by=user_id)
        )

    def update(
        self, position_id: uuid.UUID, data: JobPositionUpdate, user_id: uuid.UUID
    ) -> JobPosition:
        position = self.get(position_id, lock=True)
        for key, value in data.model_dump(exclude_unset=True).items():
            if key in ("title", "status") and value is None:
                continue
            setattr(position, key, value)
        position.updated_by = user_id
        return self.repository.save(position)

    def delete(self, position_id: uuid.UUID, user_id: uuid.UUID) -> None:
        position = self.get(position_id, lock=True)
        if self.repository.has_candidates(position_id):
            raise AppError(
                status.HTTP_409_CONFLICT,
                ErrorCode.JOB_POSITION_IN_USE,
                "Job position has candidates",
            )
        position.deleted_at = get_datetime_utc()
        position.deleted_by = user_id
        position.updated_by = user_id
        self.repository.save(position)
