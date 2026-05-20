from pydantic import Field

from app.schemas.common import ORMModel, Timestamped


class TeamCreate(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    description: str | None = None


class TeamUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=255)
    description: str | None = None


class TeamRead(ORMModel, Timestamped):
    id: int
    name: str
    description: str | None


class MembershipCreate(BaseModel):
    user_id: int
    role: str = Field(pattern="^(manager|member)$")


class MembershipRead(ORMModel, Timestamped):
    id: int
    user_id: int
    team_id: int
    role: str
