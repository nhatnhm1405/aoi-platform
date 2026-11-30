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
    ) -> tuple[list[JobPosition], int]:
        conditions: list[ColumnElement[bool]] = [col(JobPosition.deleted_at).is_(None)]
        if status is not None:
            conditions.append(col(JobPosition.status) == status)
        if q:
            escaped = q.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
            conditions.append(col(JobPosition.title).ilike(f"%{escaped}%", escape="\\"))
        count = self.session.exec(
            select(func.count()).select_from(JobPosition).where(*conditions)
        ).one()
        query = (
            select(JobPosition)
            .where(*conditions)
            .order_by(col(JobPosition.created_at).desc(), col(JobPosition.id))
            .offset(skip)
            .limit(limit)
        )
        return list(self.session.exec(query).all()), count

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
