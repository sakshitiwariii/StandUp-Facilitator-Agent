from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Notification


class NotificationRepository:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def create(self, row: Notification) -> Notification:
        self.db.add(row)
        await self.db.flush()
        await self.db.refresh(row)
        return row
