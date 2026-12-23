import logging

from sqlalchemy.exc import SQLAlchemyError

from app.repositories.system import SystemRepository
from app.schemas.health import HealthStatus

logger = logging.getLogger(__name__)


class HealthService:
    def __init__(self, system_repo: SystemRepository) -> None:
        self.system_repo = system_repo

    def check(self) -> HealthStatus:
        try:
            self.system_repo.ping()
        except SQLAlchemyError:
            logger.exception("Database health check failed")
            return HealthStatus(status="error", database="unavailable")
        return HealthStatus(status="ok", database="ok")
