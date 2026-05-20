from datetime import datetime

from pydantic import BaseModel, Field

from app.schemas.common import ORMModel, Timestamped


class StandupGenerateRequest(BaseModel):
    user_id: int
    standup_date: datetime | None = None
    send_whatsapp: bool = False


class StandupFeedbackRequest(BaseModel):
    manager_feedback: str = Field(min_length=1, max_length=8000)


class StandupRead(ORMModel, Timestamped):
    id: int
    team_id: int
    user_id: int
    standup_date: datetime
    completed_work: str | None
    in_progress_work: str | None
    blockers: str | None
    priority_items: str | None
    manager_feedback: str | None
