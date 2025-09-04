```markdown
# Standup Facilitator Agent

A lightweight agent that pulls activity from GitHub and Notion, summarizes each team member's progress using a language model, and sends updates to multiple platforms. Designed for teams who want async visibility without the overhead of manual standups.

## What It Does

1. **Fetches activity** from GitHub (commits, PRs) and Notion (task status).
2. **Maps activity to individual contributors** using GitHub usernames and platform IDs.
3. **Uses LLM APIs** to generate clear summaries (what was done, what's in progress, blockers).
4. **Formats and sends messages** to Slack, Teams, and WhatsApp in readable formats.
5. **Provides a web dashboard** for viewing standup summaries.

## How It Works

The Standup Facilitator Agent runs automatically via GitHub Actions (or can be run manually). Here's the flow:

```mermaid
flowchart TD
    A[Scheduled Trigger - GitHub Action] --> B[Auth & Setup]
    
    B --> C[GitHub API]
    C --> C1[Pull commits in last 24h]
    C --> C2[Fetch PRs created/merged]
    C --> C3[Extract metadata - author, repo, message]

    B --> D[Notion API]
    D --> D1[Fetch Task DB or Board]
    D --> D2[Parse status - In Progress, Blocked, Done]
    D --> D3[Match user activity with GitHub if possible]

    C3 --> E[Activity Aggregation Engine]
    D3 --> E

    E --> F[LLM Summarizer - GROQ/OpenAI API]
    F --> F1[Prompt engineering - What I did / Doing / Blockers]
    F1 --> G[Per-user summaries]

    G --> H[Final Stand-Up Builder]
    H --> H1[Format per-user messages]
    H --> H2[Sort + merge team-wide summary]

    H2 --> I[Multi-Platform Output]
    I --> I1[Slack via Webhook/Bot]
    I --> I2[WhatsApp via Twilio]
    I --> I3[Teams via Webhook]
    I --> I4[Web Dashboard]

    I1 --> Z[Done! Daily stand-up delivered]
    I2 --> Z
    I3 --> Z
    I4 --> Z
```

---

## Getting Started

### 1. Clone the repo and install dependencies

```bash
git clone https://github.com/your-username/standup-facilitator-agent.git
cd standup-facilitator-agent
pip install -r requirements.txt
```

---

## Configuration Guide

### A. Set your team's GitHub and platform info

Open the `config.ini` file and fill in your team details under `[members]`. This is how the agent links GitHub activity to platform updates:

```ini
[members]
member1_github = github-username-1
member1_slack_id = U12345678
member1_teams_id = 12345678-1234-1234-1234-123456789012

member2_github = github-username-2  
member2_slack_id = U87654321
member2_teams_id = 87654321-4321-4321-4321-210987654321
```

Add one line per user for each platform you use. IDs must match exactly.

---

### B. Configure settings

Also in `config.ini`, set your preferred LLM provider and model under `[settings]`:

```ini
[settings]
llm_provider = groq  # or "openai"
model = llama3-70b-8192  # or gpt-3.5-turbo, etc.

# Choose posting methods: slack, teams, whatsapp (comma-separated)
posting_methods = slack, whatsapp

# Update the channel for Slack messages
slack_channel = #daily-standup
```

Choose the GitHub mode:

`mode = org` — fetch activity from all organization repositories\
`mode = repo` — fetch from a single specified repo

```ini
[settings]
mode = org  ; or "repo"
organization = your-org-name  ; required if mode is "org"
owner = your-username         ; required if mode is "repo"
repo = your-repo-name  
```

---

## Web Dashboard

The Standup Facilitator Agent includes a Flask-based web dashboard for viewing standup summaries.

### Accessing the Dashboard

1. **Run the dashboard server:**
   ```bash
   python dashboard.py
   ```

2. **Open your browser** and navigate to:
   ```
   http://localhost:5000
   ```

### Dashboard Features

- **View latest standup summary** in a clean, formatted interface
- **Real-time updates** when new standups are generated
- **Responsive design** works on desktop and mobile devices

The dashboard reads from `latest_summary.txt` which is automatically updated each time the agent runs.

---

## Add Required Secrets

You'll need these for the Standup Facilitator Agent to fetch data and send messages.

Go to:  
**Repository → Settings → Secrets and variables → Actions → New repository secret**

Add the following:

| Secret Name         | Description                              |
|---------------------|------------------------------------------|
| `GITHUB_TOKEN`      | GitHub Personal Access Token             |
| `SLACK_BOT_TOKEN`   | Slack Bot Token (if using Slack)         |
| `NOTION_TOKEN`      | Your Notion integration token            |
| `GROQ_API_KEY`      | API key for Groq LLM summarization       |
| `OPENAI_API_KEY`    | API key for OpenAI LLM summarization     |
| `DATABASE_ID`       | Notion database ID (where your tasks live) |
| `TWILIO_ACCOUNT_SID`| Twilio Account SID (for WhatsApp)        |
| `TWILIO_AUTH_TOKEN` | Twilio Auth Token (for WhatsApp)         |
| `TEAMS_WEBHOOK_URL` | Microsoft Teams Incoming Webhook URL     |

**Note:** You only need the API key for your chosen LLM provider (Groq or OpenAI).

---

### C. GitHub Actions: Auto-Run Daily

This project includes a GitHub Action that can run the Standup Facilitator Agent automatically every day.

#### To **enable** the daily auto-run:

1. Open `.github/workflows/standup.yaml`.
2. **Uncomment** the `schedule:` section and keep `workflow_dispatch:` to allow both daily automatic runs and manual triggers.

```yaml
on:
  schedule:
    - cron: '42 16 * * *'  # Runs every day at 4:42 PM UTC
  workflow_dispatch:       # Allows you to run it manually
```

#### **Customizing the Trigger Time**

You can adjust the cron expression to change the time of day when the agent runs.

## Platform Integrations

### Microsoft Teams Integration

Requires Microsoft 365 (business or enterprise) account to use the Teams integration for Webhook.

### WhatsApp Integration

The Standup Facilitator Agent supports WhatsApp integration using Twilio's WhatsApp API.

#### Setup WhatsApp Integration

1. **Create a Twilio Account** at [Twilio](https://www.twilio.com)
2. **Enable WhatsApp** on Twilio and get your WhatsApp number
3. **Configure WhatsApp Settings** in `config.ini`:

```ini
[settings]
posting_methods = slack, whatsapp
whatsapp_from = +14155238886  # Your Twilio WhatsApp number
whatsapp_to = +1234567890     # Individual number
# OR for group: whatsapp_to = group:12345678901234567890@g.us
# OR multiple: whatsapp_to = +1234567890, group:12345678901234567890@g.us
```

### Using Multiple Platforms

Configure multiple platforms in `posting_methods`:

```ini
# Single platform
posting_methods = slack

# Multiple platforms  
posting_methods = slack, whatsapp

# All platforms
posting_methods = slack, teams, whatsapp
```

---

## Run Locally

If you want to test before pushing:

```bash
python -m agent.standup_agent
```

Make sure the required environment variables are available. You can use a `.env` file or export them in your shell.

To run with the dashboard:

```bash
# Terminal 1 - Run the agent
python -m agent.standup_agent

# Terminal 2 - Start the dashboard
python dashboard.py
```

Then visit `http://localhost:5000` to view the dashboard.

---

## Example Output

![Standup Example](https://github.com/user-attachments/assets/c792ada8-eb8e-4692-b99a-67fb66d409f8)

---

## Project Structure

```
standup-facilitator-agent/
├── agent/                 # Core agent logic
├── llm_providers/         # LLM provider implementations
├── tools/                 # Platform-specific tools
├── templates/             # Dashboard templates
├── config.ini            # Main configuration
├── dashboard.py          # Flask dashboard server
├── requirements.txt      # Python dependencies
└── README.md            # This file
```

## Extending the Agent

You can plug in other tools like Jira, Linear, or custom sources. Update the fetchers in `tools/` directory and adjust the prompt logic in `agent/standup_agent.py`.

---

## Recent Changes & Improvements

- **Added Flask Dashboard:** Web interface for viewing standup summaries
- **Multi-Platform Support:** Slack, Teams, and WhatsApp integration
- **Multiple LLM Providers:** Support for both Groq and OpenAI APIs
- **Configurable Model Selection:** Choose your preferred LLM model
- **Notion Integration:** Task tracking from Notion databases
- **Improved Error Handling:** Better error messages and recovery
- **Web Dashboard:** Real-time standup summary viewing

## Note

- Set required environment variables before running
- Ensure your Notion database is shared with your integration
- Configure only the platforms you actually use
- The dashboard requires Flask: `pip install flask`

