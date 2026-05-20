import asyncio
from datetime import UTC, datetime, timedelta

from sqlalchemy.ext.asyncio import AsyncSession

from app.exceptions import AppError, NotFoundError
from app.integrations.openai_summarizer import summarize_standup
from app.integrations.whatsapp import send_whatsapp_text
from app.models import Notification, Standup, User
from app.repositories.activity_repository import ActivityRepository
from app.repositories.standup_repository import StandupRepository
from app.repositories.user_repository import UserRepository
from app.repositories.notification_repository import NotificationRepository
from app.services.team_service import TeamService


class StandupService:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db
        self.activities = ActivityRepository(db)
        self.standups = StandupRepository(db)
        self.users = UserRepository(db)
        self.notifications = NotificationRepository(db)
        self.teams = TeamService(db)

    async def generate_standup(
        self,
        actor: User,
        team_id: int,
        target_user_id: int,
        *,
        send_whatsapp: bool = False,
        standup_date: datetime | None = None,
    ) -> Standup:
        target = await self.users.get_by_id(target_user_id)
        if not target:
            raise NotFoundError("Target user not found")
        await self.teams.assert_team_member(target_user_id, team_id)

        if actor.id != target_user_id:
            await self.teams.assert_team_manager(actor.id, team_id)

        since = datetime.now(UTC) - timedelta(days=1)
        rows = await self.activities.list_since(team_id, target_user_id, since)
        if not rows:
            rows = await self.activities.list_for_team(team_id, user_id=None, limit=120)

        lines: list[str] = []
        for a in rows:
            lines.append(f"- [{a.source}] {a.title} @ {a.occurred_at.isoformat()}")

        activities_text = "\n".join(lines) if lines else "No structured activity captured in the window."

        try:
            summary = await asyncio.to_thread(summarize_standup, activities_text)
        except Exception as exc:  # noqa: BLE001
            raise AppError(f"AI summarization failed: {exc}") from exc

        when = standup_date or datetime.now(UTC)
        standup = Standup(
            team_id=team_id,
            user_id=target_user_id,
            standup_date=when,
            completed_work=str(summary.get("completed_work", "")),
            in_progress_work=str(summary.get("in_progress_work", "")),
            blockers=str(summary.get("blockers", "")),
            priority_items=str(summary.get("priority_items", "")),
            raw_ai_response=str(summary),
        )
        standup = await self.standups.create(standup)

        if send_whatsapp:
            if not target.phone_e164:
                raise AppError("Target user has no phone_e164 configured for WhatsApp")
            body = (
                f"Daily standup ({when.date().isoformat()})\n\n"
                f"Completed:\n{standup.completed_work}\n\n"
                f"In progress:\n{standup.in_progress_work}\n\n"
                f"Blockers:\n{standup.blockers}\n\n"
                f"Priorities:\n{standup.priority_items}"
            )
            notif = Notification(
                user_id=target.id,
                team_id=team_id,
                channel="whatsapp",
                payload={"body": body},
                status="pending",
            )
            notif = await self.notifications.create(notif)
            try:
                await asyncio.to_thread(send_whatsapp_text, target.phone_e164, body)
                notif.status = "sent"
                notif.sent_at = datetime.now(UTC)
            except Exception as exc:  # noqa: BLE001
                notif.status = "failed"
                notif.error_message = str(exc)[:4000]
            await self.db.flush()

        return standup

    async def add_manager_feedback(self, actor: User, team_id: int, standup_id: int, feedback: str) -> Standup:
        await self.teams.assert_team_manager(actor.id, team_id)
        standup = await self.standups.get(standup_id)
        if not standup or standup.team_id != team_id:
            raise NotFoundError("Standup not found")
        standup.manager_feedback = feedback
        await self.db.flush()
        await self.db.refresh(standup)
        return standup
