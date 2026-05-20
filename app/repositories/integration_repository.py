from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Integration


class IntegrationRepository:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def get(self, integration_id: int) -> Integration | None:
        res = await self.db.execute(select(Integration).where(Integration.id == integration_id))
        return res.scalar_one_or_none()

    async def get_by_team_provider(self, team_id: int, provider: str) -> Integration | None:
        res = await self.db.execute(
            select(Integration).where(Integration.team_id == team_id, Integration.provider == provider),
        )
        return res.scalar_one_or_none()

    async def list_for_team(self, team_id: int) -> list[Integration]:
        res = await self.db.execute(select(Integration).where(Integration.team_id == team_id))
        return list(res.scalars().all())

    async def upsert(self, row: Integration) -> Integration:
        self.db.add(row)
        await self.db.flush()
        await self.db.refresh(row)
        return row
