"""
ics_export.py - export reminders, weekly routines and pending tasks as an
.ics calendar file that can be imported into Google Calendar, Apple
Calendar or Outlook. Those apps then send the phone notifications.
"""

from datetime import date, datetime, timedelta, timezone

import streamlit as st

import database

WEEKDAYS = [
    "Monday", "Tuesday", "Wednesday", "Thursday",
    "Friday", "Saturday", "Sunday",
]
DAY_CODES = ["MO", "TU", "WE", "TH", "FR", "SA", "SU"]

REMINDER_MINUTES = 15
ROUTINE_MINUTES = 30


# ---------------------------------------------------------------------
# iCalendar helpers
# ---------------------------------------------------------------------

def _escape(text):
    return (
        str(text)
        .replace("\\", "\\\\")
        .replace(";", "\\;")
        .replace(",", "\\,")
        .replace("\r\n", "\\n")
        .replace("\n", "\\n")
    )


def _fold(line):
    """Fold long lines to 75 octets as required by the iCalendar format."""
    out = []
    current = ""
    size = 0

    for ch in line:
        n = len(ch.encode("utf-8"))
        if size + n > 75:
            out.append(current)
            current = " " + ch
            size = 1 + n
        else:
            current += ch
            size += n

    out.append(current)
    return "\r\n".join(out)


def _alarm(trigger, text):
    return [
        "BEGIN:VALARM",
        f"TRIGGER:{trigger}",
        "ACTION:DISPLAY",
        f"DESCRIPTION:{_escape(text)}",
        "END:VALARM",
    ]


def _routine_days(raw):
    """Same parsing rules as the app, including repair of old records."""
    if not raw:
        return []

    parts = [p.strip() for p in str(raw).split(",") if p.strip()]
    if all(p in WEEKDAYS for p in parts):
        return parts

    combined = "".join(parts)
    recovered = []
    while combined:
        for day in WEEKDAYS:
            if combined.startswith(day):
                recovered.append(day)
                combined = combined[len(day):]
                break
        else:
            return [p for p in parts if p in WEEKDAYS]
    return recovered


def _local(dt):
    # "Floating" time: shows at the same clock time in whatever timezone
    # the calendar app uses.
    return dt.strftime("%Y%m%dT%H%M%S")


# ---------------------------------------------------------------------
# Build the calendar
# ---------------------------------------------------------------------

def build_ics(reminders, routines, tasks,
              include_reminders=True,
              include_routines=True,
              include_tasks=True):
    """Return (ics_text, number_of_events)."""
    today = date.today()
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    events = []

    # ---- reminders (upcoming, not completed) ----
    if include_reminders:
        for r in reminders:
            if r[4]:
                continue
            try:
                start = datetime.combine(
                    date.fromisoformat(r[2]),
                    datetime.strptime(r[3], "%H:%M").time(),
                )
            except (TypeError, ValueError):
                continue
            if start.date() < today:
                continue

            end = start + timedelta(minutes=REMINDER_MINUTES)
            events.append(
                [
                    "BEGIN:VEVENT",
                    f"UID:dc-reminder-{r[0]}@mydailycompanion",
                    f"DTSTAMP:{stamp}",
                    f"DTSTART:{_local(start)}",
                    f"DTEND:{_local(end)}",
                    f"SUMMARY:{_escape('⏰ ' + str(r[1]))}",
                ]
                + _alarm("PT0M", r[1])
                + ["END:VEVENT"]
            )

    # ---- weekly routines (repeat every week) ----
    if include_routines:
        for r in routines:
            days = _routine_days(r[3])
            if not days:
                continue
            try:
                clock = datetime.strptime(r[2], "%H:%M").time()
            except (TypeError, ValueError):
                continue

            indexes = {WEEKDAYS.index(d) for d in days}
            first = next(
                today + timedelta(days=i)
                for i in range(7)
                if (today + timedelta(days=i)).weekday() in indexes
            )
            start = datetime.combine(first, clock)
            end = start + timedelta(minutes=ROUTINE_MINUTES)
            by_day = ",".join(DAY_CODES[i] for i in sorted(indexes))

            events.append(
                [
                    "BEGIN:VEVENT",
                    f"UID:dc-routine-{r[0]}@mydailycompanion",
                    f"DTSTAMP:{stamp}",
                    f"DTSTART:{_local(start)}",
                    f"DTEND:{_local(end)}",
                    f"RRULE:FREQ=WEEKLY;BYDAY={by_day}",
                    f"SUMMARY:{_escape('🔁 ' + str(r[1]))}",
                ]
                + _alarm("PT0M", r[1])
                + ["END:VEVENT"]
            )

    # ---- pending tasks (all-day events on the due date) ----
    if include_tasks:
        for t in tasks:
            if t[3]:
                continue
            try:
                due = date.fromisoformat(t[2])
            except (TypeError, ValueError):
                continue
            if due < today:
                continue

            events.append(
                [
                    "BEGIN:VEVENT",
                    f"UID:dc-task-{t[0]}@mydailycompanion",
                    f"DTSTAMP:{stamp}",
                    f"DTSTART;VALUE=DATE:{due.strftime('%Y%m%d')}",
                    f"DTEND;VALUE=DATE:{(due + timedelta(days=1)).strftime('%Y%m%d')}",
                    f"SUMMARY:{_escape('📝 Due: ' + str(t[1]) + ' (' + str(t[5]) + ')')}",
                ]
                + _alarm("PT9H", f"Task due today: {t[1]}")
                + ["END:VEVENT"]
            )

    header = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//My Daily Companion//EN",
        "CALSCALE:GREGORIAN",
        "METHOD:PUBLISH",
        "X-WR-CALNAME:My Daily Companion",
    ]

    lines = header + [line for event in events for line in event] + [
        "END:VCALENDAR"
    ]
    text = "\r\n".join(_fold(line) for line in lines) + "\r\n"
    return text, len(events)


# ---------------------------------------------------------------------
# Streamlit section
# ---------------------------------------------------------------------

def render():
    st.write(
        "Download your schedule as a calendar file, then import it into "
        "Google Calendar, Apple Calendar or Outlook. Your calendar app "
        "will then send the notifications on your phone."
    )

    col1, col2, col3 = st.columns(3)

    with col1:
        inc_reminders = st.checkbox(
            "⏰ Upcoming reminders", value=True, key="ics_reminders"
        )
    with col2:
        inc_routines = st.checkbox(
            "🔁 Weekly routines", value=True, key="ics_routines"
        )
    with col3:
        inc_tasks = st.checkbox(
            "📝 Pending tasks", value=True, key="ics_tasks"
        )

    text, count = build_ics(
        database.get_reminders(),
        database.get_routines(),
        database.get_tasks(),
        inc_reminders,
        inc_routines,
        inc_tasks,
    )

    if count == 0:
        st.info("Nothing to export yet for the selected options.")
        return

    st.download_button(
        label=f"⬇️ Download calendar file ({count} events)",
        data=text.encode("utf-8"),
        file_name="my_daily_companion.ics",
        mime="text/calendar",
        key="ics_download",
    )

    st.caption(
        "This is a snapshot. After adding or changing items, download a "
        "fresh file. Routines repeat every week from the next matching day."
    )

    with st.expander("How to import the file"):
        st.markdown(
            "**Google Calendar (computer):** calendar.google.com → ⚙️ "
            "Settings → *Import & export* → choose the file → *Import*.\n\n"
            "**iPhone / Mac:** open the downloaded file and tap *Add All*.\n\n"
            "**Outlook:** File → Open & Export → Import/Export → "
            "*Import an iCalendar (.ics)*.\n\n"
            "**Notifications:** Apple Calendar uses the alert stored in the "
            "file. Google Calendar uses its own default notification "
            "settings, so check *Settings → your calendar → Event "
            "notifications*.\n\n"
            "If you re-import later and see duplicates, delete the old "
            "imported events first."
        )
