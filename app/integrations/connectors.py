from datetime import datetime, timedelta, UTC

import httpx
from tenacity import retry, stop_after_attempt, wait_exponential_jitter

from app.utils.logging import get_logger

log = get_logger(__name__)


def _since_default() -> datetime:
    return datetime.now(UTC) - timedelta(days=1)


@retry(stop=stop_after_attempt(4), wait=wait_exponential_jitter(initial=1, max=20), reraise=True)
def fetch_github_commits(token: str, owner: str, repo: str, since: datetime | None = None) -> list[dict]:
    since = since or _since_default()
    url = f"https://api.github.com/repos/{owner}/{repo}/commits"
    headers = {
        "Authorization": f"Bearer {token}",
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
    }
    params = {"since": since.isoformat(), "per_page": 50}
    with httpx.Client(timeout=45.0) as client:
        r = client.get(url, headers=headers, params=params)
        r.raise_for_status()
        data = r.json()
        log.info("github_commits_fetched", extra={"owner": owner, "repo": repo, "count": len(data)})
        return data


@retry(stop=stop_after_attempt(4), wait=wait_exponential_jitter(initial=1, max=20), reraise=True)
def fetch_notion_database_pages(token: str, database_id: str, page_size: int = 50) -> list[dict]:
    url = f"https://api.notion.com/v1/databases/{database_id}/query"
    headers = {
        "Authorization": f"Bearer {token}",
        "Notion-Version": "2022-06-28",
        "Content-Type": "application/json",
    }
    body: dict = {"page_size": page_size}
    with httpx.Client(timeout=45.0) as client:
        r = client.post(url, headers=headers, json=body)
        r.raise_for_status()
        payload = r.json()
        results = payload.get("results", [])
        log.info("notion_pages_fetched", extra={"database_id": database_id, "count": len(results)})
        return results


@retry(stop=stop_after_attempt(4), wait=wait_exponential_jitter(initial=1, max=20), reraise=True)
def fetch_slack_channel_history(bot_token: str, channel_id: str, oldest_ts: float | None = None) -> list[dict]:
    url = "https://slack.com/api/conversations.history"
    headers = {"Authorization": f"Bearer {bot_token}"}
    params: dict[str, str | float] = {"channel": channel_id, "limit": 50}
    if oldest_ts is not None:
        params["oldest"] = oldest_ts
    with httpx.Client(timeout=45.0) as client:
        r = client.get(url, headers=headers, params=params)
        r.raise_for_status()
        payload = r.json()
        if not payload.get("ok"):
            raise RuntimeError(payload.get("error", "slack_api_error"))
        messages = payload.get("messages", [])
        log.info("slack_history_fetched", extra={"channel": channel_id, "count": len(messages)})
        return messages
