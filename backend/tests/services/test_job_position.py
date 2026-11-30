import uuid

import pytest
from fastapi import HTTPException
from sqlmodel import Session

from app.models import Candidate, JobPosition, JobStatus, User, UserRole
from app.repositories.job_position import JobPositionRepository
from app.schemas.job_position import JobPositionCreate, JobPositionUpdate
from app.services.job_position import JobPositionService


def test_position_lifecycle_and_candidate_guard(db: Session) -> None:
    user = User(
        email=f"{uuid.uuid4()}@example.com",
        full_name="HR",
        password_hash="x",
        role=UserRole.hr,
    )
    db.add(user)
    db.commit()
    service = JobPositionService(JobPositionRepository(db))
    position = service.create(JobPositionCreate(title="Backend Engineer"), user.id)
    assert position.status == JobStatus.open
    assert service.list_page(skip=0, limit=50, status=None, q="backend").count >= 1
    service.update(position.id, JobPositionUpdate(status="closed"), user.id)
    assert service.get(position.id).status == JobStatus.closed
    candidate = Candidate(
        full_name="Candidate",
        email=f"{uuid.uuid4()}@example.com",
        job_position_id=position.id,
        created_by=user.id,
    )
    db.add(candidate)
    db.commit()
    with pytest.raises(HTTPException) as exc:
        service.delete(position.id, user.id)
    assert exc.value.status_code == 409
    assert isinstance(exc.value.detail, dict)
    assert exc.value.detail["code"] == "JOB_POSITION_IN_USE"
    db.delete(candidate)
    db.commit()
    service.delete(position.id, user.id)
    deleted = db.get(JobPosition, position.id)
    assert deleted is not None and deleted.deleted_at is not None
    with pytest.raises(HTTPException) as exc:
        service.get(position.id)
    assert exc.value.status_code == 404
