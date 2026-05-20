import os

import httpx
import streamlit as st

API_BASE = os.environ.get("STANDUP_API_URL", "http://localhost:8000").rstrip("/")
API = f"{API_BASE}/api/v1"


def _headers() -> dict[str, str]:
    token = st.session_state.get("token")
    if not token:
        return {}
    return {"Authorization": f"Bearer {token}"}


def login(email: str, password: str) -> str:
    r = httpx.post(f"{API}/auth/login", json={"email": email, "password": password}, timeout=30.0)
    r.raise_for_status()
    return str(r.json()["access_token"])


def fetch_teams() -> list[dict]:
    r = httpx.get(f"{API}/teams", headers=_headers(), timeout=30.0)
    r.raise_for_status()
    return list(r.json())


def fetch_activities(team_id: int) -> list[dict]:
    r = httpx.get(f"{API}/teams/{team_id}/activities", headers=_headers(), timeout=30.0)
    r.raise_for_status()
    return list(r.json())


def fetch_standups(team_id: int) -> list[dict]:
    r = httpx.get(f"{API}/teams/{team_id}/standups", headers=_headers(), timeout=30.0)
    r.raise_for_status()
    return list(r.json())


def fetch_tasks(team_id: int) -> list[dict]:
    r = httpx.get(f"{API}/teams/{team_id}/tasks", headers=_headers(), timeout=30.0)
    r.raise_for_status()
    return list(r.json())


def trigger_sync(team_id: int) -> None:
    r = httpx.post(f"{API}/teams/{team_id}/sync", headers=_headers(), timeout=30.0)
    r.raise_for_status()


def generate_standup(team_id: int, user_id: int, send_whatsapp: bool) -> dict:
    r = httpx.post(
        f"{API}/teams/{team_id}/standups/generate",
        headers=_headers(),
        json={"user_id": user_id, "send_whatsapp": send_whatsapp},
        timeout=120.0,
    )
    r.raise_for_status()
    return dict(r.json())


def create_task(team_id: int, title: str, assignees: list[int]) -> dict:
    r = httpx.post(
        f"{API}/teams/{team_id}/tasks",
        headers=_headers(),
        json={"title": title, "assignee_user_ids": assignees},
        timeout=30.0,
    )
    r.raise_for_status()
    return dict(r.json())


st.set_page_config(page_title="Standup Agent", layout="wide")

st.title("Standup Agent — Admin Dashboard")

if "token" not in st.session_state:
    st.session_state.token = None

if not st.session_state.token:
    st.subheader("Login")
    email = st.text_input("Email")
    password = st.text_input("Password", type="password")
    if st.button("Sign in"):
        try:
            st.session_state.token = login(email, password)
            st.success("Signed in")
            st.rerun()
        except httpx.HTTPError as exc:
            st.error(f"Login failed: {exc}")
    st.stop()

if st.sidebar.button("Logout"):
    st.session_state.token = None
    st.rerun()

st.sidebar.success("Authenticated")

try:
    teams = fetch_teams()
except httpx.HTTPError as exc:
    st.error(f"Could not load teams: {exc}")
    st.stop()

team_labels = {f"{t['name']} (#{t['id']})": t["id"] for t in teams}
choice = st.sidebar.selectbox("Team", options=list(team_labels.keys()) or ["(no teams)"])
team_id = team_labels.get(choice)

if team_id is None:
    st.info("Create a team via the API (`POST /teams`) or register another user — you have no teams yet.")
    st.stop()

tab_act, tab_stand, tab_tasks, tab_ops = st.tabs(["Activity", "Standups", "Tasks", "Operations"])

with tab_act:
    st.subheader("Recent activity")
    if st.button("Refresh activity"):
        st.rerun()
    try:
        rows = fetch_activities(team_id)
    except httpx.HTTPError as exc:
        st.error(str(exc))
        rows = []
    for row in rows[:200]:
        st.write(f"**{row['source']}** — {row['title']} — `{row['occurred_at']}`")

with tab_stand:
    st.subheader("Standups")
    if st.button("Refresh standups"):
        st.rerun()
    try:
        standups = fetch_standups(team_id)
    except httpx.HTTPError as exc:
        st.error(str(exc))
        standups = []
    for s in standups:
        with st.expander(f"Standup #{s['id']} — user {s['user_id']} — {s['standup_date']}"):
            st.markdown(f"**Completed**\n\n{s.get('completed_work')}")
            st.markdown(f"**In progress**\n\n{s.get('in_progress_work')}")
            st.markdown(f"**Blockers**\n\n{s.get('blockers')}")
            st.markdown(f"**Priorities**\n\n{s.get('priority_items')}")
            if s.get("manager_feedback"):
                st.info(f"Manager feedback: {s['manager_feedback']}")

    st.divider()
    st.subheader("Generate standup (manager or self)")
    uid = st.number_input("Target user id", min_value=1, step=1, value=1)
    send_wa = st.checkbox("Send WhatsApp (requires phone on user + WA configured)", value=False)
    if st.button("Generate"):
        with st.spinner("Calling API / OpenAI…"):
            try:
                out = generate_standup(team_id, int(uid), send_wa)
                st.success("Created standup")
                st.json(out)
            except httpx.HTTPError as exc:
                st.error(f"Failed: {exc}")

with tab_tasks:
    st.subheader("Tasks")
    if st.button("Refresh tasks"):
        st.rerun()
    try:
        tasks = fetch_tasks(team_id)
    except httpx.HTTPError as exc:
        st.error(str(exc))
        tasks = []
    for t in tasks:
        st.write(f"- **{t['title']}** — status `{t['status']}` — id `{t['id']}`")

    st.divider()
    st.subheader("Create task (manager)")
    title = st.text_input("Task title")
    assignees_raw = st.text_input("Assignee user ids (comma-separated)", value="")
    if st.button("Create task"):
        assignees = [int(x.strip()) for x in assignees_raw.split(",") if x.strip().isdigit()]
        try:
            created = create_task(team_id, title, assignees)
            st.success("Created")
            st.json(created)
        except httpx.HTTPError as exc:
            st.error(str(exc))

with tab_ops:
    st.subheader("Background sync")
    st.caption("Queues a Celery job to pull GitHub / Notion / Slack based on team integrations.")
    if st.button("Queue ingestion"):
        try:
            trigger_sync(team_id)
            st.success("Queued `ingest_team_activity`")
        except httpx.HTTPError as exc:
            st.error(str(exc))
