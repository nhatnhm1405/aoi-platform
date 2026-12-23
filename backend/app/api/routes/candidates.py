import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request, Response
from starlette.concurrency import run_in_threadpool

from app.api.candidate_cv import read_cv
from app.api.deps import CandidateServiceDep, require_role
from app.models import User, UserRole
from app.schemas.candidate import (
    CandidateCreate,
    CandidateDetail,
    CandidatePublic,
    CandidatesPublic,
    CandidateStatus,
    CandidateUpdate,
)
from app.services.cv_storage import MEDIA_TYPES

router = APIRouter(prefix="/candidates", tags=["candidates"])
Reader = Annotated[User, Depends(require_role(UserRole.admin, UserRole.hr))]
HR = Annotated[User, Depends(require_role(UserRole.hr))]


@router.get("/", response_model=CandidatesPublic)
def list_candidates(
    service: CandidateServiceDep,
    _reader: Reader,
    skip: Annotated[int, Query(ge=0)] = 0,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    job_position_id: uuid.UUID | None = None,
    status: CandidateStatus | None = None,
    q: Annotated[str | None, Query(max_length=320)] = None,
) -> CandidatesPublic:
    return service.list_page(
        skip=skip, limit=limit, job_position_id=job_position_id, status=status, q=q
    )


@router.post("/", response_model=CandidatePublic, status_code=201)
def create_candidate(
    service: CandidateServiceDep, hr: HR, body: CandidateCreate
) -> CandidatePublic:
    return service.create(body, hr.id)


@router.get("/{candidate_id}", response_model=CandidateDetail)
def get_candidate(
    candidate_id: uuid.UUID, service: CandidateServiceDep, _reader: Reader
) -> CandidateDetail:
    return service.get(candidate_id)


@router.patch("/{candidate_id}", response_model=CandidatePublic)
def update_candidate(
    candidate_id: uuid.UUID,
    service: CandidateServiceDep,
    hr: HR,
    body: CandidateUpdate,
) -> CandidatePublic:
    return service.update(candidate_id, body, hr.id)


@router.delete("/{candidate_id}", status_code=204)
def delete_candidate(
    candidate_id: uuid.UUID, service: CandidateServiceDep, hr: HR
) -> Response:
    service.delete(candidate_id, hr.id)
    return Response(status_code=204)


@router.put(
    "/{candidate_id}/cv",
    response_model=CandidatePublic,
    openapi_extra={
        "requestBody": {
            "required": True,
            "content": {
                "multipart/form-data": {
                    "schema": {
                        "type": "object",
                        "required": ["file"],
                        "properties": {"file": {"type": "string", "format": "binary"}},
                    }
                }
            },
        }
    },
)
async def upload_cv(
    candidate_id: uuid.UUID, service: CandidateServiceDep, hr: HR, request: Request
) -> CandidatePublic:
    data, suffix = await read_cv(request)
    return await run_in_threadpool(service.upload_cv, candidate_id, hr.id, data, suffix)


@router.get(
    "/{candidate_id}/cv",
    response_class=Response,
    responses={
        200: {
            "content": {
                mime: {"schema": {"type": "string", "format": "binary"}}
                for mime in MEDIA_TYPES.values()
            }
        }
    },
)
def download_cv(
    candidate_id: uuid.UUID, service: CandidateServiceDep, _reader: Reader
) -> Response:
    data, suffix = service.download_cv(candidate_id)
    return Response(
        content=data,
        media_type=MEDIA_TYPES[suffix],
        headers={
            "Content-Disposition": f'attachment; filename="candidate-{candidate_id}{suffix}"',
            "X-Content-Type-Options": "nosniff",
            "Cache-Control": "no-store",
        },
    )
