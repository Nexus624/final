from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

ComponentStatus = Literal["ok", "degraded", "not_configured", "error"]


class DependencyHealth(BaseModel):
    name: str = Field(examples=["database"])
    status: ComponentStatus
    detail: str


class HealthResponse(BaseModel):
    status: Literal["ok", "degraded"] = Field(
        description="'ok' when the API is serving requests; 'degraded' if a configured dependency fails."
    )
    service: str
    version: str
    environment: str
    timestamp: datetime
    uptime_seconds: float
    dependencies: list[DependencyHealth]
