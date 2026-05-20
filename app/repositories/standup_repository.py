from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Standup


class StandupRepository:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def create(self, row: Standup) -> Standup:
        self.db.add(row)
        await self.db.flush()
        await self.db.refresh(row)
        return row

    async def list_for_team(self, team_id: int, limit: int = 50) -> list[Standup]:
        res = await self.db.execute(
            select(Standup).where(Standup.team_id == team_id).order_by(Standup.standup_date.desc()).limit(limit),
        )
        return list(res.scalars().all())

    async def get(self, standup_id: int) -> Standup | None:
        return await self.db.get(Standup, standup_id)
