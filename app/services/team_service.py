from sqlalchemy.ext.asyncio import AsyncSession

from app.exceptions import AppError, ForbiddenError, NotFoundError
from app.models import Membership, Team, User
from app.repositories.team_repository import MembershipRepository, TeamRepository
from app.repositories.user_repository import UserRepository
from app.schemas.team import TeamCreate, TeamUpdate


class TeamService:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db
        self.teams = TeamRepository(db)
        self.memberships = MembershipRepository(db)
        self.users = UserRepository(db)

    async def create_team(self, creator: User, data: TeamCreate) -> Team:
        team = Team(name=data.name, description=data.description)
        team = await self.teams.create(team)
        membership = Membership(user_id=creator.id, team_id=team.id, role="manager")
        await self.memberships.create(membership)
        return team

    async def assert_team_member(self, user_id: int, team_id: int) -> Membership:
        m = await self.memberships.get(user_id, team_id)
        if not m:
            raise ForbiddenError("Not a member of this team")
        return m

    async def assert_team_manager(self, user_id: int, team_id: int) -> Membership:
        m = await self.assert_team_member(user_id, team_id)
        if m.role != "manager":
            raise ForbiddenError("Manager role required")
        return m

    async def update_team(self, actor: User, team_id: int, data: TeamUpdate) -> Team:
        await self.assert_team_manager(actor.id, team_id)
        team = await self.teams.get_team(team_id)
        if not team:
            raise NotFoundError("Team not found")
        if data.name is not None:
            team.name = data.name
        if data.description is not None:
            team.description = data.description
        return await self.teams.save(team)

    async def add_member(self, actor: User, team_id: int, user_id: int, role: str) -> Membership:
        await self.assert_team_manager(actor.id, team_id)
        user = await self.users.get_by_id(user_id)
        if not user:
            raise NotFoundError("User not found")
        if await self.memberships.get(user_id, team_id):
            raise AppError("User already in team")
        m = Membership(user_id=user_id, team_id=team_id, role=role)
        return await self.memberships.create(m)

    async def list_memberships(self, team_id: int) -> list[Membership]:
        return await self.memberships.list_for_team(team_id)
