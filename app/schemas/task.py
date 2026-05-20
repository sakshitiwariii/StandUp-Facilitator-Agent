from datetime import datetime

from pydantic import BaseModel, Field

from app.schemas.common import ORMModel, Timestamped


class TaskCreate(BaseModel):
    title: str = Field(min_length=1, max_length=512)
    description: str | None = None
    priority: str | None = Field(default=None, max_length=64)
    due_at: datetime | None = None
    assignee_user_ids: list[int] = Field(default_factory=list)


class TaskUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=512)
    description: str | None = None
    status: str | None = Field(default=None, pattern="^(todo|in_progress|done|cancelled)$")
    priority: str | None = None
    due_at: datetime | None = None


class TaskRead(ORMModel, Timestamped):
    id: int
    team_id: int
    title: str
    description: str | None
    created_by_id: int | None
    status: str
    priority: str | None
    due_at: datetime | None


class TaskAssignmentRead(ORMModel):
    id: int
    task_id: int
    user_id: int
    assigned_by_id: int | None
    status: str
    assigned_at: datetime
