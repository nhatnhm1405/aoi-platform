from typing import Literal

from sqlmodel import SQLModel


class EvaluationRetryAccepted(SQLModel):
    status: Literal["processing"] = "processing"
