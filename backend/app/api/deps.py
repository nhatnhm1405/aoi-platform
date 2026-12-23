from collections.abc import Callable, Generator
from functools import lru_cache
from typing import Annotated

import jwt
from fastapi import Depends, Request
from fastapi.security import OAuth2PasswordBearer
from jwt.exceptions import InvalidTokenError
from pydantic import ValidationError
from sqlmodel import Session

from app.core import security
from app.core.config import settings
from app.core.db import engine
from app.core.errors import forbidden_role, not_authenticated
from app.models import User, UserRole
from app.repositories.candidate import CandidateRepository
from app.repositories.candidate_access import CandidateAccessRepository
from app.repositories.dashboard import DashboardRepository
from app.repositories.evaluation import DISPATCH_KEY, EvaluationRepository
from app.repositories.interview_flow import InterviewFlowRepository
from app.repositories.interview_session import InterviewSessionRepository
from app.repositories.job_position import JobPositionRepository
from app.repositories.question import QuestionRepository
from app.repositories.system import SystemRepository
from app.repositories.user import UserRepository
from app.schemas.auth import TokenPayload
from app.services.ai import AIService
from app.services.ai.factory import build_ai_service
from app.services.auth import AuthService
from app.services.candidate import CandidateService
from app.services.candidate_access import CandidateAccessService
from app.services.dashboard import DashboardService
from app.services.dev_ai_demo import DevAIDemoService
from app.services.evaluation import EvaluationService
from app.services.health import HealthService
from app.services.interview_flow import InterviewFlowService
from app.services.interview_session import InterviewSessionService
from app.services.job_position import JobPositionService
from app.services.question import QuestionService
from app.services.user import UserService

reusable_oauth2 = OAuth2PasswordBearer(
    tokenUrl=f"{settings.API_V1_STR}/auth/login",
    # A missing token is rejected in `get_current_user`, with our error body.
    auto_error=False,
)


@lru_cache
def get_ai_service() -> AIService:
    """One AI client per process, chosen by `AI_PROVIDER`."""
    return build_ai_service(settings)


def get_db(
    request: Request, ai: Annotated[AIService, Depends(get_ai_service)]
) -> Generator[Session]:
    with Session(engine) as session:
        jobs = getattr(request.state, "evaluation_jobs", {})
        session.info[DISPATCH_KEY] = lambda session_id, generation: jobs.update(
            {(session_id, generation): ai}
        )
        yield session


SessionDep = Annotated[Session, Depends(get_db)]
TokenDep = Annotated[str | None, Depends(reusable_oauth2)]


# Repositories: receive the DB session.
def get_user_repository(session: SessionDep) -> UserRepository:
    return UserRepository(session)


def get_system_repository(session: SessionDep) -> SystemRepository:
    return SystemRepository(session)


UserRepositoryDep = Annotated[UserRepository, Depends(get_user_repository)]
SystemRepositoryDep = Annotated[SystemRepository, Depends(get_system_repository)]


# Services: receive repositories (or other services).
def get_user_service(user_repo: UserRepositoryDep) -> UserService:
    return UserService(user_repo)


UserServiceDep = Annotated[UserService, Depends(get_user_service)]


def get_auth_service(user_service: UserServiceDep) -> AuthService:
    return AuthService(user_service)


def get_health_service(system_repo: SystemRepositoryDep) -> HealthService:
    return HealthService(system_repo)


AuthServiceDep = Annotated[AuthService, Depends(get_auth_service)]
HealthServiceDep = Annotated[HealthService, Depends(get_health_service)]


AIServiceDep = Annotated[AIService, Depends(get_ai_service)]


def get_dev_ai_demo_service(ai: AIServiceDep) -> DevAIDemoService:
    return DevAIDemoService(ai)


DevAIDemoServiceDep = Annotated[DevAIDemoService, Depends(get_dev_ai_demo_service)]


def get_current_user(user_service: UserServiceDep, token: TokenDep) -> User:
    """The signed-in Admin or HR. The user is read from the database on every
    request, so a deactivated account is rejected even with a valid token."""
    if token is None:
        raise not_authenticated()
    try:
        payload = jwt.decode(
            token, settings.SECRET_KEY, algorithms=[security.ALGORITHM]
        )
        token_data = TokenPayload.model_validate(payload)
    except InvalidTokenError, ValidationError:
        raise not_authenticated()
    user = user_service.get_user(token_data.sub)
    if user is None or not user.is_active:
        raise not_authenticated()
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


def require_role(*roles: UserRole) -> Callable[[User], User]:
    """Dependency that lets only the given roles in and returns the user.

    Roles do not include each other: an endpoint open to both lists both.
    """

    def check_role(current_user: CurrentUser) -> User:
        if current_user.role not in roles:
            raise forbidden_role()
        return current_user

    return check_role


AdminUser = Annotated[User, Depends(require_role(UserRole.admin))]


def get_job_position_service(session: SessionDep) -> JobPositionService:
    return JobPositionService(JobPositionRepository(session))


JobPositionServiceDep = Annotated[JobPositionService, Depends(get_job_position_service)]


def get_candidate_service(session: SessionDep) -> CandidateService:
    return CandidateService(
        CandidateRepository(session), JobPositionRepository(session)
    )


CandidateServiceDep = Annotated[CandidateService, Depends(get_candidate_service)]


def get_question_service(session: SessionDep) -> QuestionService:
    return QuestionService(QuestionRepository(session), JobPositionRepository(session))


QuestionServiceDep = Annotated[QuestionService, Depends(get_question_service)]


def get_interview_session_service(session: SessionDep) -> InterviewSessionService:
    return InterviewSessionService(
        InterviewSessionRepository(session),
        CandidateRepository(session),
        JobPositionRepository(session),
    )


InterviewSessionServiceDep = Annotated[
    InterviewSessionService, Depends(get_interview_session_service)
]


def get_candidate_access_service(session: SessionDep) -> CandidateAccessService:
    return CandidateAccessService(CandidateAccessRepository(session))


CandidateAccessServiceDep = Annotated[
    CandidateAccessService, Depends(get_candidate_access_service)
]


def get_interview_flow_service(
    session: SessionDep, ai: AIServiceDep
) -> InterviewFlowService:
    return InterviewFlowService(InterviewFlowRepository(session), ai)


InterviewFlowServiceDep = Annotated[
    InterviewFlowService, Depends(get_interview_flow_service)
]


def get_dashboard_service(session: SessionDep) -> DashboardService:
    return DashboardService(
        DashboardRepository(session), InterviewSessionRepository(session)
    )


DashboardServiceDep = Annotated[DashboardService, Depends(get_dashboard_service)]


def get_evaluation_service(session: SessionDep) -> EvaluationService:
    return EvaluationService(EvaluationRepository(session))


EvaluationServiceDep = Annotated[EvaluationService, Depends(get_evaluation_service)]
