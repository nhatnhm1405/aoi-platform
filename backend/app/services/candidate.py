import uuid

from fastapi import status

from app.core.errors import AppError, ErrorCode, not_found
from app.models import Candidate, JobStatus, get_datetime_utc
from app.repositories.candidate import (
    CandidateDuplicateError,
    CandidateRepository,
    CandidateRow,
)
from app.repositories.job_position import JobPositionRepository
from app.schemas.candidate import (
    CandidateCreate,
    CandidateDetail,
    CandidatePublic,
    CandidateSessionPublic,
    CandidatesPublic,
    CandidateStatus,
    CandidateUpdate,
)
from app.services import cv_storage


class CandidateService:
    def __init__(
        self, repository: CandidateRepository, positions: JobPositionRepository
    ) -> None:
        self.repository = repository
        self.positions = positions

    def _get(self, candidate_id: uuid.UUID, *, lock: bool = False) -> Candidate:
        candidate = self.repository.get(candidate_id, lock=lock)
        if candidate is None:
            raise not_found("Candidate")
        return candidate

    @staticmethod
    def _public(row: CandidateRow) -> CandidatePublic:
        candidate, title, state = row
        return CandidatePublic.model_validate(
            {
                **candidate.model_dump(),
                "job_position_title": title,
                "status": state,
                "has_cv": candidate.cv_file_path is not None,
            }
        )

    def _save(self, candidate: Candidate) -> CandidatePublic:
        try:
            saved = self.repository.save(candidate)
        except CandidateDuplicateError:
            raise AppError(
                status.HTTP_409_CONFLICT,
                ErrorCode.CANDIDATE_DUPLICATE,
                "A candidate with this email already exists for this position",
            )
        return self._public(self.repository.describe(saved.id))

    def _open_position(self, position_id: uuid.UUID) -> None:
        # Same position lock as #14: deletion/closing and candidate writes serialize.
        position = self.positions.get(position_id, lock=True)
        if position is None:
            raise not_found("Job position")
        if position.status == JobStatus.closed:
            raise AppError(
                status.HTTP_409_CONFLICT,
                ErrorCode.JOB_POSITION_CLOSED,
                "Cannot add candidates to a closed position",
            )

    def list_page(
        self,
        *,
        skip: int,
        limit: int,
        job_position_id: uuid.UUID | None,
        status: CandidateStatus | None,
        q: str | None,
    ) -> CandidatesPublic:
        rows, count = self.repository.list_page(
            skip=skip, limit=limit, job_position_id=job_position_id, status=status, q=q
        )
        return CandidatesPublic(data=[self._public(row) for row in rows], count=count)

    def get(self, candidate_id: uuid.UUID) -> CandidateDetail:
        self._get(candidate_id)
        public = self._public(self.repository.describe(candidate_id))
        return CandidateDetail(
            **public.model_dump(),
            sessions=[
                CandidateSessionPublic.model_validate(session)
                for session in self.repository.sessions(candidate_id)
            ],
        )

    def create(self, data: CandidateCreate, user_id: uuid.UUID) -> CandidatePublic:
        self._open_position(data.job_position_id)
        return self._save(Candidate(**data.model_dump(), created_by=user_id))

    def update(
        self, candidate_id: uuid.UUID, data: CandidateUpdate, user_id: uuid.UUID
    ) -> CandidatePublic:
        candidate = self._get(candidate_id, lock=True)
        if (
            data.job_position_id is not None
            and data.job_position_id != candidate.job_position_id
        ):
            if self.repository.has_sessions(candidate_id):
                raise AppError(
                    status.HTTP_409_CONFLICT,
                    ErrorCode.CANDIDATE_HAS_SESSIONS,
                    "Cannot change position after an interview session exists",
                )
            self._open_position(data.job_position_id)
        for key, value in data.model_dump(exclude_unset=True).items():
            setattr(candidate, key, value)
        candidate.updated_by = user_id
        return self._save(candidate)

    def upload_cv(
        self, candidate_id: uuid.UUID, user_id: uuid.UUID, data: bytes, suffix: str
    ) -> CandidatePublic:
        name = cv_storage.store(data, suffix)
        try:
            candidate = self._get(candidate_id, lock=True)
            previous = candidate.cv_file_path
            candidate.cv_file_path = name
            candidate.updated_by = user_id
            self.repository.commit_cv()
        except Exception:
            cv_storage.discard(name)
            raise
        if previous:
            cv_storage.discard(previous)
        return self._public(self.repository.describe(candidate_id))

    def download_cv(self, candidate_id: uuid.UUID) -> tuple[bytes, str]:
        return cv_storage.read(self._get(candidate_id).cv_file_path)

    def delete(self, candidate_id: uuid.UUID, user_id: uuid.UUID) -> None:
        candidate = self._get(candidate_id, lock=True)
        if self.repository.has_sessions(candidate_id, active_only=True):
            raise AppError(
                status.HTTP_409_CONFLICT,
                ErrorCode.CANDIDATE_HAS_ACTIVE_SESSION,
                "Cannot delete a candidate with an open or in-progress session",
            )
        candidate.deleted_at = get_datetime_utc()
        candidate.deleted_by = user_id
        candidate.updated_by = user_id
        self.repository.save(candidate)
