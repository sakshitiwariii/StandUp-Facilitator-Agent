from datetime import datetime
from typing import Any

from app.schemas.common import ORMModel, Timestamped


class NotificationRead(ORMModel, Timestamped):
    id: int
    user_id: int
    team_id: int | None
    channel: str
    payload: dict[str, Any]
    status: str
    error_message: str | None
    sent_at: datetime | None
