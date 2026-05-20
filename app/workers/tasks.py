from __future__ import annotations

from datetime import UTC, datetime, timedelta

from sqlalchemy import select

from app.database_sync import sync_session_scope
from app.integrations.connectors import (
    fetch_github_commits,
    fetch_notion_database_pages,
    fetch_slack_channel_history,
)
from app.integrations.openai_summarizer import summarize_standup
from app.integrations.whatsapp import send_whatsapp_text
from app.models import ActivityLog, Integration, Membership, Notification, Standup, Team, User
from app.services.activity_normalize import (
    normalize_github_commit,
    normalize_notion_page,
    normalize_slack_message,
)
from app.utils.logging import get_logger
from app.workers.celery_app import celery_app

log = get_logger(__name__)


def _upsert_activity_sync(session, data: dict) -> None:
    existing = session.execute(
        select(ActivityLog).where(
            ActivityLog.team_id == data["team_id"],
            ActivityLog.source == data["source"],
            ActivityLog.external_id == data["external_id"],
        ),
    ).scalar_one_or_none()
    if existing:
        for key, val in data.items():
            setattr(existing, key, val)
    else:
        session.add(ActivityLog(**data))


def _resolve_user_id_for_github_email(session, team_id: int, email: str | None) -> int | None:
    if not email:
        return None
    stmt = (
        select(User.id)
        .join(Membership, Membership.user_id == User.id)
        .where(Membership.team_id == team_id, User.email == email.lower())
    )
    return session.execute(stmt).scalar_one_or_none()


def _list_activity_since_sync(session, team_id: int, user_id: int, since: datetime, limit: int = 200) -> list[ActivityLog]:
    q = (
        select(ActivityLog)
        .where(
            ActivityLog.team_id == team_id,
            ActivityLog.user_id == user_id,
            ActivityLog.occurred_at >= since,
        )
        .order_by(ActivityLog.occurred_at.desc())
        .limit(limit)
    )
    return list(session.execute(q).scalars().all())


def _list_team_activity_sync(session, team_id: int, limit: int = 120) -> list[ActivityLog]:
    q = select(ActivityLog).where(ActivityLog.team_id == team_id).order_by(ActivityLog.occurred_at.desc()).limit(limit)
    return list(session.execute(q).scalars().all())


def _generate_standup_sync(session, team_id: int, user_id: int, *, send_whatsapp: bool) -> Standup | None:
    from app.config import get_settings

    settings = get_settings()
    if not settings.openai_api_key:
        log.warning("standup_skipped_missing_openai")
        return None

    user = session.get(User, user_id)
    if not user:
        return None

    since = datetime.now(UTC) - timedelta(days=1)
    rows = _list_activity_since_sync(session, team_id, user_id, since)
    if not rows:
        rows = _list_team_activity_sync(session, team_id)

    lines = [f"- [{a.source}] {a.title} @ {a.occurred_at.isoformat()}" for a in rows]
    activities_text = "\n".join(lines) if lines else "No structured activity captured in the window."

    summary = summarize_standup(activities_text)
    when = datetime.now(UTC)
    standup = Standup(
        team_id=team_id,
        user_id=user_id,
        standup_date=when,
        completed_work=str(summary.get("completed_work", "")),
        in_progress_work=str(summary.get("in_progress_work", "")),
        blockers=str(summary.get("blockers", "")),
        priority_items=str(summary.get("priority_items", "")),
        raw_ai_response=str(summary),
    )
    session.add(standup)
    session.flush()

    if send_whatsapp and user.phone_e164:
        body = (
            f"Daily standup ({when.date().isoformat()})\n\n"
            f"Completed:\n{standup.completed_work}\n\n"
            f"In progress:\n{standup.in_progress_work}\n\n"
            f"Blockers:\n{standup.blockers}\n\n"
            f"Priorities:\n{standup.priority_items}"
        )
        notif = Notification(
            user_id=user.id,
            team_id=team_id,
            channel="whatsapp",
            payload={"body": body},
            status="pending",
        )
        session.add(notif)
        session.flush()
        try:
            send_whatsapp_text(user.phone_e164, body)
            notif.status = "sent"
            notif.sent_at = datetime.now(UTC)
        except Exception as exc:  # noqa: BLE001
            notif.status = "failed"
            notif.error_message = str(exc)[:4000]

    return standup


@celery_app.task(name="app.workers.tasks.ingest_team_activity")
def ingest_team_activity(team_id: int) -> dict:
    since = datetime.now(UTC) - timedelta(days=1)
    counts = {"github": 0, "notion": 0, "slack": 0}
    with sync_session_scope() as session:
        integrations = list(
            session.execute(
                select(Integration).where(Integration.team_id == team_id, Integration.is_active.is_(True)),
            ).scalars().all(),
        )
        for integration in integrations:
            if integration.provider == "github" and integration.access_token:
                owner = (integration.settings or {}).get("owner")
                repo = (integration.settings or {}).get("repo")
                if not owner or not repo:
                    continue
                commits = fetch_github_commits(integration.access_token, owner, repo, since)
                for c in commits:
                    author_email = ((c.get("commit") or {}).get("author") or {}).get("email")
                    uid = _resolve_user_id_for_github_email(session, team_id, author_email)
                    data = normalize_github_commit(team_id, c, uid)
                    _upsert_activity_sync(session, data)
                    counts["github"] += 1
            elif integration.provider == "notion" and integration.access_token:
                database_id = (integration.settings or {}).get("database_id")
                if not database_id:
                    continue
                pages = fetch_notion_database_pages(integration.access_token, database_id)
                for p in pages:
                    data = normalize_notion_page(team_id, p, None)
                    _upsert_activity_sync(session, data)
                    counts["notion"] += 1
            elif integration.provider == "slack" and integration.bot_token:
                channel_id = (integration.settings or {}).get("channel_id")
                if not channel_id:
                    continue
                messages = fetch_slack_channel_history(integration.bot_token, channel_id)
                for m in messages:
                    if m.get("subtype"):
                        continue
                    data = normalize_slack_message(team_id, m, None)
                    _upsert_activity_sync(session, data)
                    counts["slack"] += 1
    log.info("ingest_team_activity_done", extra={"team_id": team_id, "counts": counts})
    return {"team_id": team_id, "counts": counts}


@celery_app.task(name="app.workers.tasks.ingest_all_teams")
def ingest_all_teams() -> dict:
    with sync_session_scope() as session:
        team_ids = list(session.execute(select(Team.id)).scalars().all())
    for tid in team_ids:
        ingest_team_activity.delay(int(tid))
    return {"queued": len(team_ids)}


@celery_app.task(name="app.workers.tasks.generate_scheduled_standups")
def generate_scheduled_standups() -> dict:
    processed = 0
    with sync_session_scope() as session:
        teams = list(session.execute(select(Team)).scalars().all())
    for team in teams:
        with sync_session_scope() as session:
            members = list(
                session.execute(select(Membership).where(Membership.team_id == team.id)).scalars().all(),
            )
            for m in members:
                try:
                    with sync_session_scope() as s2:
                        if _generate_standup_sync(s2, team.id, m.user_id, send_whatsapp=True):
                            processed += 1
                except Exception:  # noqa: BLE001
                    log.exception("scheduled_standup_failed", extra={"team_id": team.id, "user_id": m.user_id})
    log.info("generate_scheduled_standups_done", extra={"processed": processed})
    return {"processed": processed}
