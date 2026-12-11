# 📅 My Daily Companion

A Streamlit app for managing tasks, reminders and weekly routines, with an
**agentic AI planner**.

## The AI agent
The agent runs a tool-use loop with a Groq-hosted LLM (OpenAI-compatible API):

- **Read tools** run immediately: list tasks, reminders, routines, day overview.
- **Write tools** (add/complete/delete task, add reminder/routine) are only
  *proposed*. Nothing changes until you press ✅ Approve (human-in-the-loop).
- Inputs are validated before anything is saved.

## Features
Dashboard, tasks, reminders, weekly routines, calendar, progress tracking,
CSV export, database backup, per-user private workspaces, and calendar export
(.ics) so Google/Apple/Outlook Calendar can send phone notifications.

## Run locally
```bash
pip install -r requirements.txt
streamlit run app.py
```
Open the app, create a workspace (name + PIN), then open **AI Planning
Assistant** and paste your free Groq API key (console.groq.com → API Keys).

Optional environment variables: `AGENT_MODEL` (default `openai/gpt-oss-120b`),
`AGENT_MAX_TOKENS` (default 2000; lower it if your model caps replies
at 512 tokens).

## Privacy
- Each workspace has its own SQLite file; other visitors cannot see it.
- Your Groq key is kept only in your browser session.
- Task titles and schedule data are sent to Groq when you use the AI agent.
- On free demo hosting, saved data may be reset when the app restarts.

## Files
`app.py` UI · `database.py` SQLite layer · `agent.py` agent loop and tools ·
`ai_page.py` chat and approval UI · `ics_export.py` calendar (.ics) export
