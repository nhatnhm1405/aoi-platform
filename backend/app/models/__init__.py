"""Model layer: SQLModel classes mapped to database tables (DB v0.2).

Import every table model here so `SQLModel.metadata` is complete before
Alembic or the engine uses it.
"""

from sqlmodel import SQLModel

from app.models.base import get_datetime_utc
from app.models.candidate import Candidate
from app.models.enums import (
    AnswerMode,
    EvaluationStatus,
    HrDecision,
    JobStatus,
    QuestionDifficulty,
    QuestionSource,
    QuestionStatus,
    SessionStatus,
    UserRole,
)
from app.models.evaluation import Evaluation
from app.models.evaluation_score import EvaluationScore
from app.models.interview_session import InterviewSession
from app.models.interview_turn import InterviewTurn
from app.models.job_position import JobPosition
from app.models.question import Question
from app.models.session_criterion import SessionCriterion
from app.models.session_question import SessionQuestion
from app.models.user import User

__all__ = [
    "AnswerMode",
    "Candidate",
    "Evaluation",
    "EvaluationScore",
    "EvaluationStatus",
    "HrDecision",
    "InterviewSession",
    "InterviewTurn",
    "JobPosition",
    "JobStatus",
    "Question",
    "QuestionDifficulty",
    "QuestionSource",
    "QuestionStatus",
    "SQLModel",
    "SessionCriterion",
    "SessionQuestion",
    "SessionStatus",
    "User",
    "UserRole",
    "get_datetime_utc",
]
