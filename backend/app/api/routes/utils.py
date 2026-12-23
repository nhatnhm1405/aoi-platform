from fastapi import APIRouter, Depends, Response
from pydantic.networks import EmailStr

from app.api.deps import HealthServiceDep, require_role
from app.models import UserRole
from app.schemas.common import Message
from app.schemas.health import HealthStatus
from app.utils import generate_test_email, send_email

router = APIRouter(prefix="/utils", tags=["utils"])


@router.post(
    "/test-email/",
    dependencies=[Depends(require_role(UserRole.admin))],
    status_code=201,
)
def test_email(email_to: EmailStr) -> Message:
    """
    Test emails.
    """
    email_data = generate_test_email(email_to=email_to)
    send_email(
        email_to=email_to,
        subject=email_data.subject,
        html_content=email_data.html_content,
    )
    return Message(message="Test email sent")


@router.get("/health-check/", response_model=HealthStatus)
def health_check(health_service: HealthServiceDep, response: Response) -> HealthStatus:
    """
    Run `SELECT 1` against PostgreSQL. Returns 503 when the database is unreachable.
    """
    result = health_service.check()
    if result.status != "ok":
        response.status_code = 503
    return result
