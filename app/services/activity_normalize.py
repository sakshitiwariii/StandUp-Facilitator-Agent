from datetime import UTC, datetime
from typing import Any

from app.utils.logging import get_logger

log = get_logger(__name__)


def _parse_iso(dt: str | None) -> datetime:
    if not dt:
        return datetime.now(UTC)
    s = dt.replace("Z", "+00:00") if dt.endswith("Z") else dt
    return datetime.fromisoformat(s)


def normalize_github_commit(team_id: int, commit: dict[str, Any], user_id: int | None) -> dict[str, Any]:
    sha = commit.get("sha") or ""
    commit_meta = commit.get("commit") or {}
    message = (commit_meta.get("message") or "").split("\n")[0]
    author = commit_meta.get("author") or {}
    occurred_at = _parse_iso(author.get("date"))

    return {
        "team_id": team_id,
        "user_id": user_id,
        "source": "github",
        "external_id": sha,
        "title": message[:1024] or "Commit",
        "description": commit_meta.get("message"),
        "occurred_at": occurred_at,
        "raw_metadata": commit,
        "normalized": {
            "kind": "code_commit",
            "summary": message,
            "url": commit.get("html_url"),
        },
    }


def normalize_notion_page(team_id: int, page: dict[str, Any], user_id: int | None) -> dict[str, Any]:
    pid = page.get("id") or "unknown"
    props = page.get("properties") or {}
    title = "Notion update"
    for _k, pv in props.items():
        if isinstance(pv, dict) and pv.get("type") == "title":
            parts = pv.get("title") or []
            if parts:
                title = parts[0].get("plain_text") or title
            break
    created = page.get("created_time")
    occurred_at = _parse_iso(created)

    return {
        "team_id": team_id,
        "user_id": user_id,
        "source": "notion",
        "external_id": pid,
        "title": title[:1024],
        "description": None,
        "occurred_at": occurred_at,
        "raw_metadata": page,
        "normalized": {"kind": "notion_page", "summary": title},
    }


def normalize_slack_message(team_id: int, msg: dict[str, Any], user_id: int | None) -> dict[str, Any]:
    ts = str(msg.get("ts") or "")
    text = (msg.get("text") or "").strip() or "Slack message"
    occurred_at = datetime.fromtimestamp(float(ts), tz=UTC) if ts else datetime.now(UTC)

    return {
        "team_id": team_id,
        "user_id": user_id,
        "source": "slack",
        "external_id": ts,
        "title": text[:1024],
        "description": text,
        "occurred_at": occurred_at,
        "raw_metadata": msg,
        "normalized": {"kind": "slack_message", "summary": text[:500]},
    }
