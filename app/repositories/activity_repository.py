from datetime import datetime

from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import ActivityLog


class ActivityRepository:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def upsert_activity(self, log: ActivityLog) -> ActivityLog:
        res = await self.db.execute(
            select(ActivityLog).where(
                ActivityLog.team_id == log.team_id,
                ActivityLog.source == log.source,
                ActivityLog.external_id == log.external_id,
            ),
        )
        existing = res.scalar_one_or_none()
        if existing:
            existing.title = log.title
            existing.description = log.description
            existing.occurred_at = log.occurred_at
            existing.raw_metadata = log.raw_metadata
            existing.normalized = log.normalized
            existing.user_id = log.user_id
            await self.db.flush()
            await self.db.refresh(existing)
            return existing
        self.db.add(log)
        await self.db.flush()
        await self.db.refresh(log)
        return log

    async def list_for_team(
        self,
        team_id: int,
        *,
        user_id: int | None = None,
        source: str | None = None,
        limit: int = 100,
    ) -> list[ActivityLog]:
        q = select(ActivityLog).where(ActivityLog.team_id == team_id)
        if user_id is not None:
            q = q.where(ActivityLog.user_id == user_id)
        if source:
            q = q.where(ActivityLog.source == source)
        q = q.order_by(desc(ActivityLog.occurred_at)).limit(limit)
        res = await self.db.execute(q)
        return list(res.scalars().all())

    async def list_since(
        self,
        team_id: int,
        user_id: int,
        since: datetime,
        limit: int = 200,
    ) -> list[ActivityLog]:
        q = (
            select(ActivityLog)
            .where(
                ActivityLog.team_id == team_id,
                ActivityLog.user_id == user_id,
                ActivityLog.occurred_at >= since,
            )
            .order_by(desc(ActivityLog.occurred_at))
            .limit(limit)
        )
        res = await self.db.execute(q)
        return list(res.scalars().all())
