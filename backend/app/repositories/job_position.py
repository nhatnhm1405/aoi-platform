import uuid

from sqlalchemy import ColumnElement
from sqlmodel import Session, col, func, select

from app.models import Candidate, JobPosition, JobStatus


class JobPositionRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def get(self, position_id: uuid.UUID, *, lock: bool = False) -> JobPosition | None:
        query = select(JobPosition).where(
            JobPosition.id == position_id, col(JobPosition.deleted_at).is_(None)
        )
        if lock:
            query = query.with_for_update().execution_options(populate_existing=True)
        return self.session.exec(query).first()

    def list_page(
        self, *, skip: int, limit: int, status: JobStatus | None, q: str | None
    ) -> tuple[list[tuple[JobPosition, int]], int]:
        conditions: list[ColumnElement[bool]] = [col(JobPosition.deleted_at).is_(None)]
        if status is not None:
            conditions.append(col(JobPosition.status) == status)
        if q:
            escaped = q.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
            conditions.append(col(JobPosition.title).ilike(f"%{escaped}%", escape="\\"))
        count = self.session.exec(
            select(func.count()).select_from(JobPosition).where(*conditions)
        ).one()
        candidate_counts = (
            select(Candidate.job_position_id, func.count().label("candidate_count"))
            .where(col(Candidate.deleted_at).is_(None))
            .group_by(col(Candidate.job_position_id))
            .subquery()
        )
        query = (
            select(JobPosition, func.coalesce(candidate_counts.c.candidate_count, 0))
            .outerjoin(
                candidate_counts,
                col(JobPosition.id) == candidate_counts.c.job_position_id,
            )
            .where(*conditions)
            .order_by(col(JobPosition.created_at).desc(), col(JobPosition.id))
            .offset(skip)
            .limit(limit)
        )
        return [
            (position, total) for position, total in self.session.exec(query)
        ], count

    def has_candidates(self, position_id: uuid.UUID) -> bool:
        query = (
            select(Candidate.id)
            .where(
                Candidate.job_position_id == position_id,
                col(Candidate.deleted_at).is_(None),
            )
            .limit(1)
        )
        return self.session.exec(query).first() is not None

    def save(self, position: JobPosition) -> JobPosition:
        self.session.add(position)
        self.session.commit()
        self.session.refresh(position)
        return position
