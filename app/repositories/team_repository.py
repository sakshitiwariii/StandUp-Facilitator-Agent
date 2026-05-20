from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Membership, Team


class TeamRepository:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def get_team(self, team_id: int) -> Team | None:
        res = await self.db.execute(select(Team).where(Team.id == team_id))
        return res.scalar_one_or_none()

    async def list_for_user(self, user_id: int) -> list[Team]:
        res = await self.db.execute(
            select(Team).join(Membership, Membership.team_id == Team.id).where(Membership.user_id == user_id),
        )
        return list(res.scalars().all())

    async def create(self, team: Team) -> Team:
        self.db.add(team)
        await self.db.flush()
        await self.db.refresh(team)
        return team

    async def save(self, team: Team) -> Team:
        await self.db.flush()
        await self.db.refresh(team)
        return team


class MembershipRepository:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def get(self, user_id: int, team_id: int) -> Membership | None:
        res = await self.db.execute(
            select(Membership).where(Membership.user_id == user_id, Membership.team_id == team_id),
        )
        return res.scalar_one_or_none()

    async def list_for_team(self, team_id: int) -> list[Membership]:
        res = await self.db.execute(select(Membership).where(Membership.team_id == team_id))
        return list(res.scalars().all())

    async def create(self, m: Membership) -> Membership:
        self.db.add(m)
        await self.db.flush()
        await self.db.refresh(m)
        return m
