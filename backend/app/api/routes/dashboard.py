from typing import Annotated

from fastapi import APIRouter, Depends

from app.api.deps import DashboardServiceDep, require_role
from app.models import User, UserRole
from app.schemas.dashboard import DashboardSummary

router = APIRouter(prefix="/dashboard", tags=["dashboard"])
Reader = Annotated[User, Depends(require_role(UserRole.admin, UserRole.hr))]


@router.get("/summary", response_model=DashboardSummary)
def get_summary(service: DashboardServiceDep, _reader: Reader) -> DashboardSummary:
    return service.summary()
