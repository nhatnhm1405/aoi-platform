from typing import Literal

from sqlmodel import SQLModel


class HealthStatus(SQLModel):
    status: Literal["ok", "error"]
    database: Literal["ok", "unavailable"]
