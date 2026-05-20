from datetime import datetime

from pydantic import Field

from app.schemas.common import ORMModel, Timestamped


class IntegrationUpsert(BaseModel):
    access_token: str | None = None
    refresh_token: str | None = None
    bot_token: str | None = None
    settings: dict = Field(default_factory=dict)
    webhook_secret: str | None = None
    is_active: bool = True


class IntegrationRead(ORMModel, Timestamped):
    id: int
    team_id: int
    provider: str
    settings: dict
    is_active: bool
    updated_at: datetime | None = None
    has_access_token: bool = False
    has_bot_token: bool = False
