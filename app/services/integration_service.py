from sqlalchemy.ext.asyncio import AsyncSession

from app.exceptions import AppError, NotFoundError
from app.models import Integration, User
from app.repositories.integration_repository import IntegrationRepository
from app.schemas.integration import IntegrationUpsert
from app.services.team_service import TeamService


def integration_to_read(i: Integration) -> dict:
    return {
        "id": i.id,
        "team_id": i.team_id,
        "provider": i.provider,
        "settings": i.settings or {},
        "is_active": i.is_active,
        "created_at": i.created_at,
        "updated_at": i.updated_at,
        "has_access_token": bool(i.access_token),
        "has_bot_token": bool(i.bot_token),
    }


class IntegrationService:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db
        self.integrations = IntegrationRepository(db)
        self.teams = TeamService(db)

    async def upsert(self, actor: User, team_id: int, provider: str, data: IntegrationUpsert) -> Integration:
        await self.teams.assert_team_manager(actor.id, team_id)
        if provider not in {"github", "notion", "slack"}:
            raise AppError("Invalid provider")
        existing = await self.integrations.get_by_team_provider(team_id, provider)
        if existing:
            if data.access_token is not None:
                existing.access_token = data.access_token
            if data.refresh_token is not None:
                existing.refresh_token = data.refresh_token
            if data.bot_token is not None:
                existing.bot_token = data.bot_token
            existing.settings = data.settings or existing.settings
            if data.webhook_secret is not None:
                existing.webhook_secret = data.webhook_secret
            existing.is_active = data.is_active
            await self.db.flush()
            await self.db.refresh(existing)
            return existing

        row = Integration(
            team_id=team_id,
            provider=provider,
            access_token=data.access_token,
            refresh_token=data.refresh_token,
            bot_token=data.bot_token,
            settings=data.settings or {},
            webhook_secret=data.webhook_secret,
            is_active=data.is_active,
        )
        return await self.integrations.upsert(row)

    async def list(self, actor: User, team_id: int) -> list[Integration]:
        await self.teams.assert_team_member(actor.id, team_id)
        rows = await self.integrations.list_for_team(team_id)
        return rows

    async def get_required(self, team_id: int, provider: str) -> Integration:
        row = await self.integrations.get_by_team_provider(team_id, provider)
        if not row or not row.is_active:
            raise NotFoundError(f"Active {provider} integration not found")
        return row
