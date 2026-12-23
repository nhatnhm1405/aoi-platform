import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response

from app.api.deps import JobPositionServiceDep, require_role
from app.models import JobStatus, User, UserRole
from app.schemas.job_position import (
    JobPositionCreate,
    JobPositionPublic,
    JobPositionsPublic,
    JobPositionUpdate,
)

router = APIRouter(prefix="/job-positions", tags=["job-positions"])
Reader = Annotated[User, Depends(require_role(UserRole.admin, UserRole.hr))]
HR = Annotated[User, Depends(require_role(UserRole.hr))]


@router.get("/", response_model=JobPositionsPublic)
def list_positions(
    service: JobPositionServiceDep,
    _reader: Reader,
    skip: Annotated[int, Query(ge=0)] = 0,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    status: JobStatus | None = None,
    q: Annotated[str | None, Query(max_length=200)] = None,
) -> JobPositionsPublic:
    return service.list_page(skip=skip, limit=limit, status=status, q=q)


@router.post("/", response_model=JobPositionPublic, status_code=201)
def create_position(
    service: JobPositionServiceDep, hr: HR, body: JobPositionCreate
) -> JobPositionPublic:
    return JobPositionPublic.model_validate(service.create(body, hr.id))


@router.get("/{position_id}", response_model=JobPositionPublic)
def get_position(
    position_id: uuid.UUID, service: JobPositionServiceDep, _reader: Reader
) -> JobPositionPublic:
    return JobPositionPublic.model_validate(service.get(position_id))


@router.patch("/{position_id}", response_model=JobPositionPublic)
def update_position(
    position_id: uuid.UUID,
    service: JobPositionServiceDep,
    hr: HR,
    body: JobPositionUpdate,
) -> JobPositionPublic:
    return JobPositionPublic.model_validate(service.update(position_id, body, hr.id))


@router.delete("/{position_id}", status_code=204)
def delete_position(
    position_id: uuid.UUID, service: JobPositionServiceDep, hr: HR
) -> Response:
    service.delete(position_id, hr.id)
    return Response(status_code=204)
