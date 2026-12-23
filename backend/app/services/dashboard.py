from sqlmodel import SQLModel

from app.models import get_datetime_utc
from app.repositories.dashboard import DashboardRepository
from app.repositories.interview_session import InterviewSessionRepository
from app.schemas.dashboard import (
    CandidateCounts,
    DashboardSummary,
    DecisionCounts,
    PositionCounts,
    SessionCounts,
)


def _counts[T: SQLModel](schema: type[T], values: dict[str, int]) -> T:
    """Every response category is present, including groups with no rows."""
    return schema.model_validate(
        {
            field.alias or name: values.get(field.alias or name, 0)
            for name, field in schema.model_fields.items()
        }
    )


class DashboardService:
    def __init__(
        self,
        repository: DashboardRepository,
        sessions: InterviewSessionRepository,
    ) -> None:
        self.repository = repository
        self.sessions = sessions

    def summary(self) -> DashboardSummary:
        # Same late expiry check as the session list (#20), before deriving
        # candidate states so an overdue link is not counted as interviewing.
        self.sessions.expire_due(get_datetime_utc())
        self.sessions.commit()
        return DashboardSummary(
            job_positions=_counts(PositionCounts, self.repository.position_counts()),
            candidates=_counts(CandidateCounts, self.repository.candidate_counts()),
            sessions=_counts(SessionCounts, self.repository.session_counts()),
            decisions=_counts(DecisionCounts, self.repository.decision_counts()),
        )
