"""PostgreSQL enum types of DB v0.2. Values match the DBML exactly."""

from enum import StrEnum


class UserRole(StrEnum):
    admin = "admin"
    hr = "hr"


class JobStatus(StrEnum):
    open = "open"
    closed = "closed"


class QuestionDifficulty(StrEnum):
    easy = "easy"
    medium = "medium"
    hard = "hard"


class QuestionSource(StrEnum):
    manual = "manual"
    ai = "ai"


class QuestionStatus(StrEnum):
    draft = "draft"
    active = "active"
    archived = "archived"


class SessionStatus(StrEnum):
    draft = "draft"
    open = "open"
    in_progress = "in_progress"
    completed = "completed"
    cancelled = "cancelled"
    expired = "expired"


class AnswerMode(StrEnum):
    voice = "voice"
    text = "text"


class EvaluationStatus(StrEnum):
    processing = "processing"
    completed = "completed"
    failed = "failed"


class HrDecision(StrEnum):
    pending = "pending"
    pass_ = "pass"
    fail = "fail"
