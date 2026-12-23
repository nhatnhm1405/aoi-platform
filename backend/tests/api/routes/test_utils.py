from collections.abc import Generator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.exc import OperationalError

from app.api.deps import get_system_repository
from app.core.config import settings
from app.main import app

HEALTH_URL = f"{settings.API_V1_STR}/utils/health-check/"


class BrokenSystemRepository:
    """Stand-in for a repository whose database is unreachable."""

    def ping(self) -> None:
        raise OperationalError("SELECT 1", {}, Exception("connection refused"))


@pytest.fixture
def broken_database() -> Generator[None]:
    app.dependency_overrides[get_system_repository] = BrokenSystemRepository
    yield
    app.dependency_overrides.pop(get_system_repository, None)


def test_health_check_runs_real_query(client: TestClient) -> None:
    r = client.get(HEALTH_URL)
    assert r.status_code == 200
    assert r.json() == {"status": "ok", "database": "ok"}


@pytest.mark.usefixtures("broken_database")
def test_health_check_reports_database_down(client: TestClient) -> None:
    r = client.get(HEALTH_URL)
    assert r.status_code == 503
    assert r.json() == {"status": "error", "database": "unavailable"}
