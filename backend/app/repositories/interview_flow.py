import uuid
from datetime import datetime

from sqlmodel import col, select

from app.models import InterviewSession, InterviewTurn
from app.repositories.candidate import CandidateRepository
from app.repositories.candidate_access import CandidateAccessRepository
from app.repositories.evaluation import prepare_evaluation
from app.repositories.interview_session import InterviewSessionRepository


class InterviewFlowRepository(InterviewSessionRepository):
    def by_token_hash(self, token_hash: str) -> InterviewSession | None:
        return CandidateAccessRepository(self.session).by_token_hash(token_hash)

    def lock_candidate(self, candidate_id: uuid.UUID) -> bool:
        return (
            CandidateRepository(self.session).get(candidate_id, lock=True) is not None
        )

    def turns(self, session_id: uuid.UUID) -> list[InterviewTurn]:
        return list(
            self.session.exec(
                select(InterviewTurn)
                .where(
                    InterviewTurn.session_id == session_id,
                    col(InterviewTurn.deleted_at).is_(None),
                )
                .order_by(col(InterviewTurn.turn_no))
                .execution_options(populate_existing=True)
            ).all()
        )

    def save_turn(self, turn: InterviewTurn) -> None:
        self.session.add(turn)

    def enqueue_evaluation(self, session_id: uuid.UUID, now: datetime) -> None:
        prepare_evaluation(self.session, session_id, now)
