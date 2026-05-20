# Standup Agent (MVP)

Production-minded MVP for an AI-assisted standup platform: ingest activity from **GitHub**, **Notion**, and **Slack**, normalize it into `activity_logs`, generate structured standups with **OpenAI**, optionally deliver them via **WhatsApp Cloud API**, and operate a minimal **Streamlit** dashboard on top of a **FastAPI** backend.

## Architecture (clean layout)

- `app/routers/` — HTTP routes (async FastAPI).
- `app/services/` — business rules (auth, teams, standups, tasks, integrations).
- `app/repositories/` — persistence helpers (SQLAlchemy 2 async).
- `app/models/` — ORM models + PostgreSQL indexes / constraints.
- `app/schemas/` — Pydantic request/response models.
- `app/integrations/` — outbound connectors (GitHub/Notion/Slack fetch, WhatsApp send, OpenAI).
- `app/workers/` — Celery app + Beat schedules + ingestion / scheduled standups.
- `app/prompts/` — prompt assets for summarization.
- `app/utils/` — logging, security helpers, retry helpers.
- `streamlit_app/` — temporary admin UI (JWT + httpx).

**Design choices (brief):**

- **Async API + sync workers**: FastAPI uses `asyncpg`; Celery uses `psycopg2` via `resolved_sync_database_url` to keep workers simple and reliable.
- **Thin repositories, fat services**: keeps orchestration readable without extra DDD layers.
- **Webhook + polling**: Slack/GitHub webhooks write `activity_logs` in near real time; Celery still polls APIs for backfill and Notion-style sources.
- **Retries**: outbound HTTP uses `tenacity` with exponential backoff for transient network failures.

## Quick start (Docker Compose)

```powershell
cd "c:\Users\Sourabh\OneDrive\Desktop\Standup Agent"
copy .env.example .env
# Edit .env: set SECRET_KEY (>=32 chars) and OPENAI_API_KEY at minimum.
docker compose up --build
```

Services:

- API + docs: `http://localhost:8000/docs`
- Streamlit: `http://localhost:8501`
- Postgres: `localhost:5432` (user/pass/db: `standup`)

The API container runs `alembic upgrade head` on startup, then `uvicorn`.

## Local development (without full Docker app image)

1. Start infra only:

```powershell
docker compose up -d postgres redis
```

2. Python env:

```powershell
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env
```

3. Migrate + run API:

```powershell
$env:DATABASE_URL="postgresql+asyncpg://standup:standup@localhost:5432/standup"
$env:SECRET_KEY="dev-secret-key-must-be-at-least-32-characters-long"
alembic upgrade head
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

4. Celery (separate shells, same env vars as above):

```powershell
celery -A app.workers.celery_app worker -l INFO
celery -A app.workers.celery_app beat -l INFO
```

5. Streamlit:

```powershell
$env:STANDUP_API_URL="http://localhost:8000"
streamlit run streamlit_app/main.py
```

## Environment variables

See `.env.example` for the full list. Minimum to boot:

| Variable | Purpose |
|----------|---------|
| `DATABASE_URL` | Async SQLAlchemy URL (`postgresql+asyncpg://...`) |
| `SECRET_KEY` | JWT signing secret (**>= 32 chars**) |
| `REDIS_URL` | Celery broker/result (defaults acceptable in compose) |

Optional integrations:

| Variable | Purpose |
|----------|---------|
| `AI_PROVIDER` | AI backend: `openai` or `gemini` |
| `OPENAI_API_KEY` | OpenAI API key for OpenAI provider |
| `OPENAI_MODEL` | Defaults to `gpt-4o-mini` |
| `GEMINI_API_KEY` | Gemini API key for Gemini provider |
| `GEMINI_MODEL` | Defaults to `gemini-1.5-mini` |
| `WHATSAPP_PHONE_NUMBER_ID`, `WHATSAPP_ACCESS_TOKEN` | WhatsApp Cloud API (Facebook)
| `WHATSAPP_PROVIDER` | `facebook` or `twilio` (use `twilio` for Twilio sandbox) |
| `TWILIO_ACCOUNT_SID`, `TWILIO_AUTH_TOKEN`, `TWILIO_WHATSAPP_FROM` | Twilio sandbox credentials |
| `GITHUB_WEBHOOK_SECRET`, `SLACK_SIGNING_SECRET` | Fallback verification if per-integration secret not stored |

## Integration configuration (per team)

Use `PUT /api/v1/teams/{team_id}/integrations/{provider}` (manager-only).

**GitHub (`provider=github`)**

- `access_token`: fine-grained PAT or classic token with `repo` / `read:org` as needed.
- `settings`: `{"owner": "<org_or_user>", "repo": "<repo>"}`  
- Optional `webhook_secret` stored on the row for `POST /api/v1/webhooks/github/{team_id}`.

**Notion (`provider=notion`)**

- `access_token`: internal integration token.
- `settings`: `{"database_id": "<uuid>"}`

**Slack (`provider=slack`)**

- `bot_token`: `xoxb-...` with `channels:history` (and invite bot to channel).
- `settings`: `{"channel_id": "C....", "signing_secret": "optional-per-team"}`

## Primary workflow

1. Manager configures integrations + (optionally) registers webhooks.
2. `POST /api/v1/teams/{team_id}/sync` queues `ingest_team_activity` (Celery) to pull recent items.
3. Webhooks append normalized `activity_logs` continuously.
4. `POST /api/v1/teams/{team_id}/standups/generate` loads recent logs, calls OpenAI, persists `standups`, optionally sends WhatsApp.
5. Celery Beat runs `ingest_all_teams` hourly and `generate_scheduled_standups` daily at **07:00 UTC** (tune in `app/workers/celery_app.py`).

> Scheduled standups can be expensive (OpenAI + WhatsApp). Treat Beat schedules as defaults and adjust before production.

## API surface (high level)

| Area | Method | Path |
|------|--------|------|
| Health | GET | `/api/v1/health` |
| Register | POST | `/api/v1/auth/register` |
| Login (JSON) | POST | `/api/v1/auth/login` |
| Login (OAuth2 form) | POST | `/api/v1/auth/token` |
| Profile | GET/PATCH | `/api/v1/users/me` |
| Teams | GET/POST | `/api/v1/teams` |
| Team | GET/PATCH | `/api/v1/teams/{team_id}` |
| Members | GET/POST | `/api/v1/teams/{team_id}/members` |
| Integrations | GET/PUT | `/api/v1/teams/{team_id}/integrations[...]` |
| Sync | POST | `/api/v1/teams/{team_id}/sync` |
| Activities | GET | `/api/v1/teams/{team_id}/activities` |
| Standups | GET | `/api/v1/teams/{team_id}/standups` |
| Standup | POST | `/api/v1/teams/{team_id}/standups/generate` |
| Feedback | POST | `/api/v1/teams/{team_id}/standups/{standup_id}/feedback` |
| Tasks | GET/POST/PATCH | `/api/v1/teams/{team_id}/tasks[...]` |
| Webhooks | POST | `/api/v1/webhooks/github/{team_id}`, `/api/v1/webhooks/slack/{team_id}` |

Interactive OpenAPI: `/docs` and `/redoc`.

## AI output format

Standups are stored in four sections matching the product brief:

- Completed work
- In-progress work
- Blockers
- Priority items

Prompt template: `app/prompts/standup_summary.txt`.

## Security notes (MVP)

- Tokens are never returned from integration read endpoints (`has_access_token` flags only).
- Webhook endpoints verify HMAC signatures when secrets are configured.
- Registering the `admin` role via public API is disabled; create admins directly in the database if needed.

## License

Proprietary / internal MVP — adjust as appropriate.
