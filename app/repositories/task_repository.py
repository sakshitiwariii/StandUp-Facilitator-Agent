from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models import Task, TaskAssignment


class TaskRepository:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def create_task(self, task: Task) -> Task:
        self.db.add(task)
        await self.db.flush()
        await self.db.refresh(task)
        return task

    async def create_assignment(self, a: TaskAssignment) -> TaskAssignment:
        self.db.add(a)
        await self.db.flush()
        await self.db.refresh(a)
        return a

    async def get_task(self, task_id: int) -> Task | None:
        res = await self.db.execute(
            select(Task).options(selectinload(Task.assignments)).where(Task.id == task_id),
        )
        return res.scalar_one_or_none()

    async def list_for_team(self, team_id: int, limit: int = 200) -> list[Task]:
        res = await self.db.execute(
            select(Task).options(selectinload(Task.assignments)).where(Task.team_id == team_id).limit(limit),
        )
        return list(res.scalars().all())
