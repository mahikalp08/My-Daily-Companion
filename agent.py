"""
agent.py - LLM-powered planning agent for My Daily Companion (Groq version).

Uses Groq's free, OpenAI-compatible API with tool calling.

  * READ tools (list tasks, reminders, routines, day overview) run immediately.
  * WRITE tools (add/complete/delete tasks, add reminders/routines) are NOT run.
    They are queued as "pending actions" and only executed after the user
    clicks Approve in the UI (human-in-the-loop).
"""

import json
import os
from datetime import date, datetime, timedelta

from openai import OpenAI

import database

MODEL = os.getenv("AGENT_MODEL", "openai/gpt-oss-120b")
BASE_URL = "https://api.groq.com/openai/v1"
MAX_STEPS = 8
# Some free models cap replies at 512 tokens. Raise with AGENT_MAX_TOKENS
# if your model allows more.
MAX_TOKENS = int(os.getenv("AGENT_MAX_TOKENS", "2000"))

WEEKDAYS = [
    "Monday", "Tuesday", "Wednesday", "Thursday",
    "Friday", "Saturday", "Sunday",
]

READ_TOOLS = {"list_tasks", "list_reminders", "list_routines", "get_day_overview"}
WRITE_TOOLS = {
    "add_task", "complete_task", "delete_task",
    "add_reminder", "add_routine",
}


def _tool(name, description, properties, required=None):
    return {
        "type": "function",
        "function": {
            "name": name,
            "description": description,
            "parameters": {
                "type": "object",
                "properties": properties,
                "required": required or [],
            },
        },
    }


TOOLS = [
    _tool(
        "list_tasks",
        "List the user's tasks with id, title, due_date, priority and completed flag.",
        {"status": {"type": "string", "enum": ["pending", "completed", "all"],
                    "description": "Which tasks to return. Defaults to pending."}},
    ),
    _tool(
        "list_reminders",
        "List reminders (id, title, date, time, completed). Optionally filter to one date.",
        {"date": {"type": "string", "description": "YYYY-MM-DD (optional)"}},
    ),
    _tool("list_routines", "List recurring weekly routines (id, title, time, days).", {}),
    _tool(
        "get_day_overview",
        "Everything on a specific date: tasks due, reminders, and routines "
        "scheduled for that weekday. Use this to find free time before planning.",
        {"date": {"type": "string", "description": "YYYY-MM-DD"}},
        ["date"],
    ),
    _tool(
        "add_task",
        "Propose adding a new task. Requires user approval before it is saved.",
        {"title": {"type": "string"},
         "due_date": {"type": "string", "description": "YYYY-MM-DD"},
         "priority": {"type": "string", "enum": ["High", "Medium", "Low"]}},
        ["title", "due_date", "priority"],
    ),
    _tool(
        "complete_task",
        "Propose marking a task as completed (use an id from list_tasks). Requires approval.",
        {"task_id": {"type": "integer"}},
        ["task_id"],
    ),
    _tool(
        "delete_task",
        "Propose deleting a task (use an id from list_tasks). Requires approval.",
        {"task_id": {"type": "integer"}},
        ["task_id"],
    ),
    _tool(
        "add_reminder",
        "Propose adding a reminder at a date and time. Requires approval.",
        {"title": {"type": "string"},
         "date": {"type": "string", "description": "YYYY-MM-DD"},
         "time": {"type": "string", "description": "24h HH:MM"}},
        ["title", "date", "time"],
    ),
    _tool(
        "add_routine",
        "Propose adding a recurring weekly routine. Requires approval.",
        {"title": {"type": "string"},
         "time": {"type": "string", "description": "24h HH:MM"},
         "days": {"type": "array", "items": {"type": "string", "enum": WEEKDAYS}}},
        ["title", "time", "days"],
    ),
]


def build_system_prompt():
    today = date.today()
    # Give the model a ready-made calendar so it never guesses weekdays.
    calendar_lines = "\n".join(
        f"  {(today + timedelta(days=i)).isoformat()} = "
        f"{(today + timedelta(days=i)).strftime('%A')}"
        + (" (today)" if i == 0 else " (tomorrow)" if i == 1 else "")
        for i in range(10)
    )
    return (
        "You are the planning agent inside 'My Daily Companion', a personal "
        "task, reminder and routine app.\n"
        f"Today is {today.strftime('%A')}, {today.isoformat()}.\n"
        "Calendar (use ONLY these weekday names, never work them out yourself):\n"
        f"{calendar_lines}\n\n"
        "Rules:\n"
        "1. Always call the read tools first. Use only data they return. "
        "NEVER invent tasks, meals, breaks, study blocks or any other activity "
        "that is not in the user's data.\n"
        "2. To plan a day: call get_day_overview for that date and list_tasks, "
        "then place only the real pending tasks into the free gaps around the "
        "existing routines and reminders. Task lengths: High 60 min, "
        "Medium 45 min, Low 30 min.\n"
        "3. To actually schedule something, CALL the add_reminder tool for each "
        "task block (title like 'Work on: <task>'). Do not just describe it in "
        "text. Calls are only proposals; the user approves them in the app.\n"
        "4. If there are no pending tasks or none are overdue, say so in one "
        "line. Do not make up work.\n"
        "5. Dates are YYYY-MM-DD, times 24h HH:MM.\n"
        "6. Reply in under 120 words as a short bullet list. Never write long "
        "tables. Finish your sentences."
    )


# ---------------------------------------------------------------------
# HELPERS
# ---------------------------------------------------------------------

def _valid_date(value):
    try:
        date.fromisoformat(value)
        return True
    except (TypeError, ValueError):
        return False


def _valid_time(value):
    try:
        datetime.strptime(value, "%H:%M")
        return True
    except (TypeError, ValueError):
        return False


def _routine_days(raw):
    if not raw:
        return []
    return [d.strip() for d in str(raw).split(",") if d.strip() in WEEKDAYS]


def _task_dict(t):
    return {"id": t[0], "title": t[1], "due_date": t[2],
            "completed": bool(t[3]), "priority": t[5]}


def _reminder_dict(r):
    return {"id": r[0], "title": r[1], "date": r[2],
            "time": r[3], "completed": bool(r[4])}


def _routine_dict(r, on_date=None):
    d = {"id": r[0], "title": r[1], "time": r[2], "days": _routine_days(r[3])}
    if on_date:
        d["completed_on_date"] = bool(database.get_routine_status(r[0], on_date))
    return d


# ---------------------------------------------------------------------
# READ TOOLS
# ---------------------------------------------------------------------

def run_read_tool(name, args):
    if name == "list_tasks":
        status = args.get("status", "pending")
        tasks = [_task_dict(t) for t in database.get_tasks()]
        if status == "pending":
            tasks = [t for t in tasks if not t["completed"]]
        elif status == "completed":
            tasks = [t for t in tasks if t["completed"]]
        return tasks

    if name == "list_reminders":
        reminders = [_reminder_dict(r) for r in database.get_reminders()]
        if args.get("date"):
            reminders = [r for r in reminders if r["date"] == args["date"]]
        return reminders

    if name == "list_routines":
        return [_routine_dict(r) for r in database.get_routines()]

    if name == "get_day_overview":
        day = args.get("date", "")
        if not _valid_date(day):
            raise ValueError("date must be YYYY-MM-DD")
        weekday = date.fromisoformat(day).strftime("%A")
        return {
            "date": day,
            "weekday": weekday,
            "tasks_due": [_task_dict(t) for t in database.get_tasks() if t[2] == day],
            "reminders": [_reminder_dict(r) for r in database.get_reminders() if r[2] == day],
            "routines": [
                _routine_dict(r, day)
                for r in database.get_routines()
                if weekday in _routine_days(r[3])
            ],
        }

    raise ValueError(f"Unknown read tool: {name}")


# ---------------------------------------------------------------------
# WRITE TOOLS (queued, executed only after approval)
# ---------------------------------------------------------------------

def validate_write(name, args):
    """Return an error string if the proposal is invalid, else None."""
    if name == "add_task":
        if not str(args.get("title", "")).strip():
            return "title is required"
        if not _valid_date(args.get("due_date")):
            return "due_date must be YYYY-MM-DD"
        if args.get("priority") not in ("High", "Medium", "Low"):
            return "priority must be High, Medium or Low"

    elif name in ("complete_task", "delete_task"):
        ids = [t[0] for t in database.get_tasks()]
        try:
            task_id = int(args.get("task_id"))
        except (TypeError, ValueError):
            return "task_id must be an integer"
        if task_id not in ids:
            return f"No task with id {task_id}"

    elif name == "add_reminder":
        if not str(args.get("title", "")).strip():
            return "title is required"
        if not _valid_date(args.get("date")):
            return "date must be YYYY-MM-DD"
        if not _valid_time(args.get("time")):
            return "time must be HH:MM (24h)"

    elif name == "add_routine":
        if not str(args.get("title", "")).strip():
            return "title is required"
        if not _valid_time(args.get("time")):
            return "time must be HH:MM (24h)"
        days = args.get("days") or []
        if not days or any(d not in WEEKDAYS for d in days):
            return "days must be a non-empty list of full weekday names"

    return None


def describe_action(name, args):
    if name == "add_task":
        return f"📝 Add task **{args['title']}** — due {args['due_date']} ({args['priority']})"
    if name == "complete_task":
        title = next((t[1] for t in database.get_tasks() if t[0] == int(args["task_id"])), "?")
        return f"✅ Mark task **{title}** as completed"
    if name == "delete_task":
        title = next((t[1] for t in database.get_tasks() if t[0] == int(args["task_id"])), "?")
        return f"🗑️ Delete task **{title}**"
    if name == "add_reminder":
        return f"⏰ Add reminder **{args['title']}** on {args['date']} at {args['time']}"
    if name == "add_routine":
        return f"🔁 Add routine **{args['title']}** at {args['time']} on {', '.join(args['days'])}"
    return f"{name} {args}"


def execute_action(name, args):
    """Perform an approved action. Returns a short result string."""
    error = validate_write(name, args)
    if error:
        return f"Failed: {error}"

    if name == "add_task":
        database.add_task(args["title"].strip(), args["due_date"], args["priority"])
    elif name == "complete_task":
        database.update_task(int(args["task_id"]), True)
    elif name == "delete_task":
        database.delete_task(int(args["task_id"]))
    elif name == "add_reminder":
        database.add_reminder(args["title"].strip(), args["date"], args["time"])
    elif name == "add_routine":
        database.add_routine(args["title"].strip(), args["time"], args["days"])
    else:
        return f"Failed: unknown action {name}"
    return "Done"


# ---------------------------------------------------------------------
# AGENT LOOP
# ---------------------------------------------------------------------

def run_agent(messages, api_key, pending_actions):
    """
    Run the agent until it produces a final answer.

    messages        - OpenAI-format history WITHOUT the system message (mutated)
    pending_actions - list that proposed write actions are appended to
    Returns (final_text, trace).
    """
    client = OpenAI(api_key=api_key, base_url=BASE_URL)
    trace = []
    final_text = ""

    for _ in range(MAX_STEPS):
        response = client.chat.completions.create(
            model=MODEL,
            messages=[{"role": "system", "content": build_system_prompt()}] + messages,
            tools=TOOLS,
            tool_choice="auto",
            max_tokens=MAX_TOKENS,
        )

        msg = response.choices[0].message
        final_text = msg.content or ""

        assistant_entry = {"role": "assistant", "content": msg.content or ""}
        if msg.tool_calls:
            assistant_entry["tool_calls"] = [
                {
                    "id": call.id,
                    "type": "function",
                    "function": {
                        "name": call.function.name,
                        "arguments": call.function.arguments or "{}",
                    },
                }
                for call in msg.tool_calls
            ]
        messages.append(assistant_entry)

        if not msg.tool_calls:
            break

        for call in msg.tool_calls:
            name = call.function.name
            result = None

            try:
                args = json.loads(call.function.arguments or "{}")
            except json.JSONDecodeError:
                args = {}
                result = "Arguments were not valid JSON. Try again."

            if result is None:
                try:
                    if name in READ_TOOLS:
                        result = json.dumps(run_read_tool(name, args))
                        trace.append(f"🔍 {name}({json.dumps(args)})")

                    elif name in WRITE_TOOLS:
                        error = validate_write(name, args)
                        if error:
                            result = f"Rejected: {error}"
                            trace.append(f"⚠️ {name} rejected: {error}")
                        else:
                            pending_actions.append({
                                "name": name,
                                "args": args,
                                "label": describe_action(name, args),
                            })
                            result = "Queued for user approval. It has NOT been applied yet."
                            trace.append(f"📌 proposed {name}({json.dumps(args)})")
                    else:
                        result = f"Unknown tool {name}"
                except Exception as exc:
                    result = f"Error: {exc}"

            messages.append({
                "role": "tool",
                "tool_call_id": call.id,
                "content": result,
            })

    else:
        final_text = final_text or (
            "I hit my step limit before finishing. Try a narrower request."
        )

    return final_text, trace
