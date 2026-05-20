import hashlib
import hmac
import json
from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, Header, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.database import get_db
from app.models import ActivityLog, Integration, Membership, User
from app.repositories.activity_repository import ActivityRepository

router = APIRouter(prefix="/webhooks", tags=["webhooks"])


def _parse_iso(dt: str | None) -> datetime:
    if not dt:
        return datetime.now(UTC)
    s = dt.replace("Z", "+00:00") if dt.endswith("Z") else dt
    return datetime.fromisoformat(s)


def _verify_github_signature(secret: str, payload: bytes, signature: str | None) -> bool:
    if not signature or not signature.startswith("sha256="):
        return False
    mac = hmac.new(secret.encode("utf-8"), msg=payload, digestmod=hashlib.sha256)
    expected = "sha256=" + mac.hexdigest()
    return hmac.compare_digest(expected, signature)


def _verify_slack_signature(signing_secret: str, timestamp: str, body: bytes, signature: str | None) -> bool:
    if not signature or not signature.startswith("v0="):
        return False
    basestring = f"v0:{timestamp}:{body.decode('utf-8')}"
    mac = hmac.new(signing_secret.encode("utf-8"), basestring.encode("utf-8"), digestmod=hashlib.sha256)
    expected = "v0=" + mac.hexdigest()
    return hmac.compare_digest(expected, signature)


@router.post("/github/{team_id}")
async def github_webhook(
    team_id: int,
    request: Request,
    db: Annotated[AsyncSession, Depends(get_db)],
    x_hub_signature_256: Annotated[str | None, Header()] = None,
) -> dict[str, str]:
    body = await request.body()
    settings = get_settings()
    res = await db.execute(
        select(Integration).where(Integration.team_id == team_id, Integration.provider == "github"),
    )
    integration = res.scalar_one_or_none()
    secret = (integration.webhook_secret if integration else None) or settings.github_webhook_secret
    if not secret or not _verify_github_signature(secret, body, x_hub_signature_256):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Invalid signature")

    payload = json.loads(body.decode("utf-8") or "{}")
    event = request.headers.get("X-GitHub-Event", "")
    if event == "push":
        commits = payload.get("commits") or []
        for c in commits:
            sha = c.get("id") or c.get("sha")
            if not sha:
                continue
            author_email = (c.get("author") or {}).get("email")
            user_id = None
            if author_email:
                q = await db.execute(
                    select(User.id)
                    .join(Membership, Membership.user_id == User.id)
                    .where(Membership.team_id == team_id, User.email == author_email.lower()),
                )
                user_id = q.scalar_one_or_none()
            occurred_at = _parse_iso(c.get("timestamp"))
            log = ActivityLog(
                team_id=team_id,
                user_id=user_id,
                source="github",
                external_id=sha,
                title=(c.get("message") or "push").split("\n")[0][:1024],
                description=c.get("message"),
                occurred_at=occurred_at,
                raw_metadata=c,
                normalized={"kind": "push_commit"},
            )
            await ActivityRepository(db).upsert_activity(log)
    return {"status": "ok"}


@router.post("/slack/{team_id}")
async def slack_webhook(
    team_id: int,
    request: Request,
    db: Annotated[AsyncSession, Depends(get_db)],
    x_slack_request_timestamp: Annotated[str | None, Header()] = None,
    x_slack_signature: Annotated[str | None, Header()] = None,
) -> dict:
    body = await request.body()
    settings = get_settings()
    res = await db.execute(
        select(Integration).where(Integration.team_id == team_id, Integration.provider == "slack"),
    )
    integration = res.scalar_one_or_none()
    secret = (integration.settings or {}).get("signing_secret") or settings.slack_signing_secret
    if not secret or not x_slack_request_timestamp:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Slack signing not configured")

    if not _verify_slack_signature(secret, x_slack_request_timestamp, body, x_slack_signature):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Invalid Slack signature")

    payload = json.loads(body.decode("utf-8") or "{}")
    if payload.get("type") == "url_verification":
        return {"challenge": payload.get("challenge")}

    event = payload.get("event") or {}
    if event.get("type") == "message" and not event.get("subtype"):
        from app.services.activity_normalize import normalize_slack_message

        msg = normalize_slack_message(team_id, event, user_id=None)
        log = ActivityLog(**msg)
        await ActivityRepository(db).upsert_activity(log)
    return {"status": "ok"}
