from sqlalchemy.ext.asyncio import AsyncSession

from app.exceptions import NotFoundError
from app.models import Task, TaskAssignment, User
from app.repositories.task_repository import TaskRepository
from app.schemas.task import TaskCreate, TaskUpdate
from app.services.team_service import TeamService


class TaskService:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db
        self.teams = TeamService(db)
        self.tasks = TaskRepository(db)

    async def create_task(self, actor: User, team_id: int, data: TaskCreate) -> Task:
        await self.teams.assert_team_manager(actor.id, team_id)
        task = Task(
            team_id=team_id,
            title=data.title,
            description=data.description,
            created_by_id=actor.id,
            status="todo",
            priority=data.priority,
            due_at=data.due_at,
        )
        task = await self.tasks.create_task(task)
        for uid in data.assignee_user_ids:
            await self.teams.assert_team_member(uid, team_id)
            a = TaskAssignment(task_id=task.id, user_id=uid, assigned_by_id=actor.id, status="todo")
            await self.tasks.create_assignment(a)
        return task

    async def update_task(self, actor: User, team_id: int, task_id: int, data: TaskUpdate) -> Task:
        await self.teams.assert_team_manager(actor.id, team_id)
        task = await self.tasks.get_task(task_id)
        if not task or task.team_id != team_id:
            raise NotFoundError("Task not found")
        if data.title is not None:
            task.title = data.title
        if data.description is not None:
            task.description = data.description
        if data.status is not None:
            task.status = data.status
        if data.priority is not None:
            task.priority = data.priority
        if data.due_at is not None:
            task.due_at = data.due_at
        await self.db.flush()
        await self.db.refresh(task)
        return task

    async def list_tasks(self, actor: User, team_id: int) -> list[Task]:
        await self.teams.assert_team_member(actor.id, team_id)
        return await self.tasks.list_for_team(team_id)
