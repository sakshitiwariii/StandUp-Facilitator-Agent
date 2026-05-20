from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field

from app.schemas.common import ORMModel, Timestamped


class ActivityLogRead(ORMModel, Timestamped):
    id: int
    team_id: int
    user_id: int | None
    source: str
    external_id: str
    title: str
    description: str | None
    occurred_at: datetime
    raw_metadata: dict[str, Any]
    normalized: dict[str, Any]


class ActivityQuery(BaseModel):
    user_id: int | None = None
    source: str | None = None
    limit: int = Field(default=100, ge=1, le=500)
