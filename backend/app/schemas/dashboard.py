from typing import Annotated

from pydantic import Field
from sqlmodel import SQLModel

Count = Annotated[int, Field(ge=0)]


class PositionCounts(SQLModel):
    open: Count
    closed: Count


class CandidateCounts(SQLModel):
    new: Count
    interviewing: Count
    awaiting_decision: Count
    passed: Count
    failed: Count


class SessionCounts(SQLModel):
    draft: Count
    open: Count
    in_progress: Count
    completed: Count
    cancelled: Count
    expired: Count


class DecisionCounts(SQLModel):
    pending: Count
    # Keep the API key `pass` without shadowing a Python keyword.
    pass_: Count = Field(alias="pass")
    fail: Count


class DashboardSummary(SQLModel):
    job_positions: PositionCounts
    candidates: CandidateCounts
    sessions: SessionCounts
    decisions: DecisionCounts
