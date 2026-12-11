
import streamlit as st
from datetime import date, time, datetime, timedelta
import calendar
import database
import sqlite3
import csv
import io
import hashlib
import ai_page
import ics_export

# =====================================
# PAGE CONFIGURATION
# =====================================

st.set_page_config(
    page_title="My Daily Companion",
    page_icon="📅",
    layout="wide"
)


# =====================================
# DATABASE SETUP
# =====================================

# ---- Workspace login: every visitor gets their own private database ----

if "db_file" not in st.session_state:

    st.title("📅 My Daily Companion")

    st.write(
        "Enter a workspace name and a PIN to open your own private "
        "workspace. Use the same name and PIN next time to come back. "
        "Other visitors cannot see your data."
    )

    with st.form("workspace_login_form"):

        workspace_name = st.text_input("Workspace name")

        workspace_pin = st.text_input("PIN", type="password")

        open_workspace = st.form_submit_button("Open my workspace")

        if open_workspace:

            if workspace_name.strip() and workspace_pin.strip():

                digest = hashlib.sha256(
                    f"{workspace_name.strip().lower()}:{workspace_pin}"
                    .encode("utf-8")
                ).hexdigest()[:24]

                st.session_state.db_file = f"user_data/{digest}.db"
                st.session_state.workspace_name = workspace_name.strip()

                st.rerun()

            else:

                st.warning("Please enter both a workspace name and a PIN.")

    st.caption(
        "A wrong PIN simply opens a new, empty workspace. "
        "Demo hosting may reset saved data when the app restarts."
    )

    st.stop()

database.create_table()
database.create_reminders_table()
database.create_routine_tables()


# =====================================
# TODAY'S DATE
# =====================================

today = date.today()
today_string = today.strftime("%Y-%m-%d")


# =====================================
# HELPER FUNCTIONS
# =====================================

def get_routine_days(routine):

    raw_days = routine[3]

    weekdays = [
        "Monday",
        "Tuesday",
        "Wednesday",
        "Thursday",
        "Friday",
        "Saturday",
        "Sunday"
    ]

    if not raw_days:
        return []

    # Handle normally stored weekday names
    parts = [
        part.strip()
        for part in str(raw_days).split(",")
        if part.strip()
    ]

    if all(day in weekdays for day in parts):
        return parts

    # Repair old records where every letter was separated by commas
    combined = "".join(parts)

    recovered_days = []

    while combined:

        matched = False

        for day in weekdays:

            if combined.startswith(day):

                recovered_days.append(day)
                combined = combined[len(day):]
                matched = True
                break

        if not matched:
            return parts

    return recovered_days


def get_status_text(completed):
    return "✅ Completed" if completed else "⏳ Pending"


# =====================================
# SIDEBAR NAVIGATION
# =====================================

st.sidebar.title("📅 My Daily Companion")

st.sidebar.caption(
    f"Workspace: {st.session_state.get('workspace_name', '')}"
)

if st.sidebar.button("🔒 Switch workspace"):

    for key in list(st.session_state.keys()):
        del st.session_state[key]

    st.rerun()

pages = [
    "Dashboard",
    "My Tasks",
    "Reminders",
    "My Routines",
    "Smart Daily Planner",
    "AI Planning Assistant",
    "Calendar",
    "Progress"
]

if "navigation" not in st.session_state:
    st.session_state.navigation = "Dashboard"


def navigate_to(target_page):
    st.session_state.navigation = target_page


page = st.sidebar.radio(
    "Navigation",
    pages,
    key="navigation"
)


# =====================================
# DASHBOARD
# =====================================

if page == "Dashboard":

    st.title("🏠 Dashboard")

    st.write(
        "Welcome to your personal daily companion!"
    )

    tasks = database.get_tasks()
    reminders = database.get_reminders()
    routines = database.get_routines()

    total_tasks = len(tasks)

    completed_tasks = sum(
        1 for task in tasks
        if task[3] == 1
    )

    pending_tasks = total_tasks - completed_tasks

    total_reminders = len(reminders)

    pending_reminders = sum(
        1 for reminder in reminders
        if reminder[4] == 0
    )

    # ---------------------------------
    # TASK SUMMARY
    # ---------------------------------

    col1, col2, col3 = st.columns(3)

    col1.metric("Total Tasks", total_tasks)
    col2.metric("Completed Tasks", completed_tasks)
    col3.metric("Pending Tasks", pending_tasks)

    st.divider()

    # ---------------------------------
    # TASK PROGRESS
    # ---------------------------------

    st.subheader("📊 Task Progress")

    if total_tasks > 0:

        progress = completed_tasks / total_tasks

        st.progress(progress)

        st.write(
            f"{completed_tasks} out of "
            f"{total_tasks} tasks completed."
        )

    else:

        st.info("You haven't added any tasks yet.")

    st.divider()

    # ---------------------------------
    # UPCOMING DEADLINES
    # ---------------------------------

    st.subheader("📅 Upcoming Deadlines")

    upcoming_limit = today + timedelta(days=7)

    overdue_tasks = []
    upcoming_tasks = []

    for task in tasks:

        if task[3] == 0:

            due_date = date.fromisoformat(task[2])

            if due_date < today:
                overdue_tasks.append(task)

            elif due_date <= upcoming_limit:
                upcoming_tasks.append(task)

    overdue_tasks.sort(
        key=lambda task: task[2]
    )

    upcoming_tasks.sort(
        key=lambda task: task[2]
    )

    if overdue_tasks:

        st.write("🔴 **Overdue Tasks**")

        for task in overdue_tasks:

            st.error(
                f"**{task[1]}** — Due: {task[2]} — "
                f"Priority: {task[5]}"
            )

    if upcoming_tasks:

        st.write("🟡 **Due Today or Within 7 Days**")

        for task in upcoming_tasks:

            if task[2] == today_string:
                due_label = "Due Today"
            else:
                due_label = f"Due: {task[2]}"

            st.warning(
                f"**{task[1]}** — {due_label} — "
                f"Priority: {task[5]}"
            )

    if not overdue_tasks and not upcoming_tasks:

        st.success(
            "No pending deadlines in the next 7 days!"
        )

    st.divider()

    # ---------------------------------
    # TODAY'S REMINDERS
    # ---------------------------------

    st.subheader("⏰ Today's Reminders")

    today_reminders = [
        reminder for reminder in reminders
        if reminder[2] == today_string
    ]

    if today_reminders:

        for reminder in today_reminders:

            status = get_status_text(reminder[4])

            st.write(
                f"**{reminder[1]}** — "
                f"{reminder[3]} — {status}"
            )

    else:

        st.info("No reminders for today.")

    st.divider()

    # ---------------------------------
    # TODAY'S ROUTINES
    # ---------------------------------

    st.subheader("🔁 Today's Routines")

    today_day = today.strftime("%A")

    today_routines = [
        routine for routine in routines
        if today_day in get_routine_days(routine)
    ]

    if today_routines:

        for routine in today_routines:

            routine_status = database.get_routine_status(
                routine[0],
                today_string
            )

            status = get_status_text(routine_status)

            st.write(
                f"**{routine[1]}** — "
                f"{routine[2]} — {status}"
            )

    else:

        st.info("No routines scheduled for today.")

    st.divider()

    # ---------------------------------
    # DAILY SUMMARY
    # ---------------------------------

    st.subheader("📊 Daily Summary")

    today_tasks = [
        task for task in tasks
        if task[2] == today_string
    ]

    completed_today_tasks = sum(
        1 for task in today_tasks
        if task[3] == 1
    )

    completed_today_reminders = sum(
        1 for reminder in today_reminders
        if reminder[4] == 1
    )

    completed_today_routines = sum(
        1 for routine in today_routines
        if database.get_routine_status(
            routine[0],
            today_string
        )
    )

    total_daily_activities = (
        len(today_tasks)
        + len(today_reminders)
        + len(today_routines)
    )

    completed_daily_activities = (
        completed_today_tasks
        + completed_today_reminders
        + completed_today_routines
    )

    col1, col2, col3 = st.columns(3)

    col1.metric(
        "Tasks Due Today Completed",
        f"{completed_today_tasks}/{len(today_tasks)}"
    )

    col2.metric(
        "Reminders Completed",
        f"{completed_today_reminders}/{len(today_reminders)}"
    )

    col3.metric(
        "Routines Completed",
        f"{completed_today_routines}/{len(today_routines)}"
    )

    if total_daily_activities > 0:

        daily_progress = (
            completed_daily_activities
            / total_daily_activities
        )

        st.write("**Overall Daily Completion**")

        st.progress(daily_progress)

        st.write(
            f"{completed_daily_activities} out of "
            f"{total_daily_activities} activities completed."
        )

    else:

        st.info(
            "Add tasks, reminders or routines "
            "to start tracking your day."
        )

    # ---------------------------------
    # QUICK ACTIONS
    # ---------------------------------

    st.divider()

    st.subheader("⚡ Quick Actions")

    col1, col2, col3 = st.columns(3)

    with col1:

        st.button(
            "📝 Add a Task",
            use_container_width=True,
            on_click=navigate_to,
            args=("My Tasks",)
        )

    with col2:

        st.button(
            "⏰ Add a Reminder",
            use_container_width=True,
            on_click=navigate_to,
            args=("Reminders",)
        )

    with col3:

        st.button(
            "🔁 Add a Routine",
            use_container_width=True,
            on_click=navigate_to,
            args=("My Routines",)
        )


# =====================================
# MY TASKS
# =====================================

elif page == "My Tasks":

    st.title("📝 My Tasks")

    st.write(
        "Add, manage and track your daily tasks."
    )

    # ---------------------------------
    # ADD NEW TASK
    # ---------------------------------

    with st.form("add_task_form"):

        task_title = st.text_input("Task Name")

        task_due_date = st.date_input(
            "Due Date",
            value=today
        )

        task_priority = st.selectbox(
            "Priority",
            ["High", "Medium", "Low"]
        )

        submitted = st.form_submit_button("Add Task")

        if submitted:

            if task_title.strip():

                database.add_task(
                    task_title,
                    task_due_date.strftime("%Y-%m-%d"),
                    task_priority
                )

                st.success("Task added successfully!")

                st.rerun()

            else:

                st.warning("Please enter a task name.")

    st.divider()

    # ---------------------------------
    # SEARCH AND FILTER TASKS
    # ---------------------------------

    st.subheader("🔍 Search and Filter Tasks")

    col1, col2, col3 = st.columns(3)

    with col1:

        search_text = st.text_input(
            "Search by task name",
            placeholder="Enter task name..."
        )

    with col2:

        priority_filter = st.selectbox(
            "Filter by Priority",
            ["All", "High", "Medium", "Low"]
        )

    with col3:

        status_filter = st.selectbox(
            "Filter by Status",
            ["All", "Pending", "Completed"]
        )

    tasks = database.get_tasks()

    filtered_tasks = [
        task for task in tasks
        if search_text.lower() in task[1].lower()
    ]

    if priority_filter != "All":

        filtered_tasks = [
            task for task in filtered_tasks
            if task[5] == priority_filter
        ]

    if status_filter == "Pending":

        filtered_tasks = [
            task for task in filtered_tasks
            if task[3] == 0
        ]

    elif status_filter == "Completed":

        filtered_tasks = [
            task for task in filtered_tasks
            if task[3] == 1
        ]

    st.divider()

    # ---------------------------------
    # DISPLAY TASKS
    # ---------------------------------

    st.subheader("Your Tasks")

    st.write(
        f"Showing {len(filtered_tasks)} "
        f"of {len(tasks)} tasks."
    )

    if filtered_tasks:

        for task in filtered_tasks:

            col1, col2, col3 = st.columns([5, 2, 1])

            with col1:

                completed = task[3] == 1

                new_status = st.checkbox(
                    task[1],
                    value=completed,
                    key=f"task_{task[0]}"
                )

                if new_status != completed:

                    database.update_task(
                        task[0],
                        new_status
                    )

                    st.rerun()

            with col2:

                st.write(f"Due: {task[2]}")
                st.write(f"Priority: {task[5]}")

            with col3:

                if st.button(
                    "🗑️",
                    key=f"delete_task_{task[0]}"
                ):

                    database.delete_task(task[0])

                    st.rerun()

    else:

        st.info(
            "No tasks match your search or selected filters."
        )


# =====================================
# REMINDERS
# =====================================

elif page == "Reminders":

    st.title("⏰ Reminders")

    st.write(
        "Create and manage your important reminders."
    )

    with st.expander("📆 Get phone notifications (calendar export)"):

        ics_export.render()

    # ---------------------------------
    # ADD NEW REMINDER
    # ---------------------------------

    with st.form("add_reminder_form"):

        reminder_title = st.text_input("Reminder Name")

        reminder_date = st.date_input(
            "Reminder Date",
            value=today
        )

        reminder_time = st.time_input(
            "Reminder Time",
            value=time(9, 0)
        )

        submitted = st.form_submit_button("Add Reminder")

        if submitted:

            if reminder_title.strip():

                database.add_reminder(
                    reminder_title,
                    reminder_date.strftime("%Y-%m-%d"),
                    reminder_time.strftime("%H:%M")
                )

                st.success("Reminder added successfully!")

                st.rerun()

            else:

                st.warning("Please enter a reminder name.")

    st.divider()

    # ---------------------------------
    # SEARCH AND FILTER REMINDERS
    # ---------------------------------

    st.subheader("🔍 Search and Filter Reminders")

    reminders = database.get_reminders()

    col1, col2 = st.columns(2)

    with col1:

        search_text = st.text_input(
            "Search by reminder name",
            placeholder="Enter reminder name..."
        )

    with col2:

        status_filter = st.selectbox(
            "Filter by Status",
            ["All", "Pending", "Completed"]
        )

    date_filter = st.selectbox(
        "Filter by Date",
        ["All Dates", "Today", "Upcoming", "Past"]
    )

    # ---------------------------------
    # APPLY FILTERS
    # ---------------------------------

    filtered_reminders = [
        reminder for reminder in reminders
        if search_text.lower() in reminder[1].lower()
    ]

    if status_filter == "Pending":

        filtered_reminders = [
            reminder for reminder in filtered_reminders
            if reminder[4] == 0
        ]

    elif status_filter == "Completed":

        filtered_reminders = [
            reminder for reminder in filtered_reminders
            if reminder[4] == 1
        ]

    if date_filter == "Today":

        filtered_reminders = [
            reminder for reminder in filtered_reminders
            if reminder[2] == today_string
        ]

    elif date_filter == "Upcoming":

        filtered_reminders = [
            reminder for reminder in filtered_reminders
            if reminder[2] > today_string
        ]

    elif date_filter == "Past":

        filtered_reminders = [
            reminder for reminder in filtered_reminders
            if reminder[2] < today_string
        ]

    filtered_reminders.sort(
        key=lambda reminder: (
            reminder[2],
            reminder[3]
        )
    )

    st.divider()

    # ---------------------------------
    # DISPLAY REMINDERS
    # ---------------------------------

    st.subheader("Your Reminders")

    st.write(
        f"Showing {len(filtered_reminders)} "
        f"of {len(reminders)} reminders."
    )

    if filtered_reminders:

        for reminder in filtered_reminders:

            col1, col2, col3 = st.columns([5, 2, 1])

            with col1:

                completed = reminder[4] == 1

                new_status = st.checkbox(
                    reminder[1],
                    value=completed,
                    key=f"reminder_{reminder[0]}"
                )

                if new_status != completed:

                    database.update_reminder(
                        reminder[0],
                        new_status
                    )

                    st.rerun()

            with col2:

                st.write(f"Date: {reminder[2]}")
                st.write(f"Time: {reminder[3]}")

            with col3:

                if st.button(
                    "🗑️",
                    key=f"delete_reminder_{reminder[0]}"
                ):

                    database.delete_reminder(reminder[0])

                    st.rerun()

    else:

        st.info(
            "No reminders match your search or selected filters."
        )


# =====================================
# MY ROUTINES
# =====================================

elif page == "My Routines":

    st.title("🔁 My Routines")

    st.write(
        "Create and manage your recurring weekly routines."
    )

    weekdays = [
        "Monday",
        "Tuesday",
        "Wednesday",
        "Thursday",
        "Friday",
        "Saturday",
        "Sunday"
    ]

    # ---------------------------------
    # ADD NEW ROUTINE
    # ---------------------------------

    with st.form("add_routine_form"):

        routine_title = st.text_input("Routine Name")

        routine_time = st.time_input(
            "Routine Time",
            value=time(7, 0)
        )

        routine_days = st.multiselect(
            "Select Days",
            weekdays
        )

        submitted = st.form_submit_button("Add Routine")

        if submitted:

            if routine_title.strip() and routine_days:

                database.add_routine(
                    routine_title,
                    routine_time.strftime("%H:%M"),
                    routine_days
)

                st.success("Routine added successfully!")

                st.rerun()

            else:

                st.warning(
                    "Please enter a routine name "
                    "and select at least one day."
                )

    st.divider()

    # ---------------------------------
    # SEARCH AND FILTER ROUTINES
    # ---------------------------------

    st.subheader("🔍 Search and Filter Routines")

    routines = database.get_routines()

    col1, col2 = st.columns(2)

    with col1:

        search_text = st.text_input(
            "Search by routine name",
            placeholder="Enter routine name..."
        )

    with col2:

        day_filter = st.selectbox(
            "Filter by Day",
            ["All Days"] + weekdays
        )

    status_filter = st.selectbox(
        "Today's Completion Status",
        ["All", "Completed", "Pending"]
    )

    filtered_routines = [
        routine for routine in routines
        if search_text.lower() in routine[1].lower()
    ]

    if day_filter != "All Days":

        filtered_routines = [
            routine for routine in filtered_routines
            if day_filter in get_routine_days(routine)
        ]

    filtered_routines.sort(
        key=lambda routine: routine[2]
    )

    if status_filter != "All":

        status_filtered_routines = []

        for routine in filtered_routines:

            scheduled_today = (
                today.strftime("%A")
                in get_routine_days(routine)
            )

            if not scheduled_today:
                continue

            completed = database.get_routine_status(
                routine[0],
                today_string
            )

            if status_filter == "Completed" and completed:

                status_filtered_routines.append(routine)

            elif status_filter == "Pending" and not completed:

                status_filtered_routines.append(routine)

        filtered_routines = status_filtered_routines

    st.divider()

    # ---------------------------------
    # DISPLAY ROUTINES
    # ---------------------------------

    st.subheader("Your Routines")

    st.write(
        f"Showing {len(filtered_routines)} "
        f"of {len(routines)} routines."
    )

    if filtered_routines:

        for routine in filtered_routines:

            st.write(f"**{routine[1]}**")
            st.write(f"Time: {routine[2]}")
            st.write(f"Days: {routine[3]}")

            col1, col2 = st.columns([5, 1])

            with col1:

                if today.strftime("%A") in get_routine_days(routine):

                    completed = database.get_routine_status(
                        routine[0],
                        today_string
                    )

                    new_status = st.checkbox(
                        "Completed today",
                        value=bool(completed),
                        key=f"routine_{routine[0]}"
                    )

                    if new_status != bool(completed):

                        database.update_routine_status(
                            routine[0],
                            today_string,
                            new_status
                        )

                        st.rerun()

                else:

                    st.caption("Not scheduled for today.")

            with col2:

                if st.button(
                    "🗑️ Delete",
                    key=f"delete_routine_{routine[0]}"
                ):

                    database.delete_routine(routine[0])

                    st.rerun()

            st.divider()

    else:

        st.info(
            "No routines match your search or selected filters."
        )


# =====================================
# SMART DAILY PLANNER
# =====================================

elif page == "Smart Daily Planner":

    st.title("🧠 Smart Daily Planner")

    st.write(
        "Your pending tasks organised by due date and priority."
    )

    tasks = database.get_tasks()

    pending_tasks = [
        task for task in tasks
        if task[3] == 0
    ]

    overdue_tasks = []
    today_tasks = []
    upcoming_tasks = []

    # ---------------------------------
    # ORGANISE TASKS
    # ---------------------------------

    for task in pending_tasks:

        due_date = datetime.strptime(
            task[2],
            "%Y-%m-%d"
        ).date()

        if due_date < today:

            overdue_tasks.append(task)

        elif due_date == today:

            today_tasks.append(task)

        else:

            upcoming_tasks.append(task)

    priority_order = {
        "High": 1,
        "Medium": 2,
        "Low": 3
    }

    overdue_tasks.sort(
        key=lambda task: priority_order.get(task[5], 4)
    )

    today_tasks.sort(
        key=lambda task: priority_order.get(task[5], 4)
    )

    upcoming_tasks.sort(
        key=lambda task: (
            datetime.strptime(
                task[2],
                "%Y-%m-%d"
            ).date(),
            priority_order.get(task[5], 4)
        )
    )

    # ---------------------------------
    # PLANNER SUMMARY
    # ---------------------------------

    st.subheader("📊 Your Task Summary")

    col1, col2, col3 = st.columns(3)

    col1.metric("Total Pending", len(pending_tasks))
    col2.metric("Overdue", len(overdue_tasks))
    col3.metric("Due Today", len(today_tasks))

    st.divider()

    # ---------------------------------
    # DISPLAY PLANNER TASKS
    # ---------------------------------

    def display_planner_tasks(task_list):

        for task in task_list:

            col1, col2 = st.columns([5, 2])

            with col1:

                new_status = st.checkbox(
                    task[1],
                    value=False,
                    key=f"planner_task_{task[0]}"
                )

                if new_status:

                    database.update_task(
                        task[0],
                        True
                    )

                    st.rerun()

            with col2:

                st.write(f"Due: {task[2]}")
                st.write(f"Priority: {task[5]}")

    # ---------------------------------
    # OVERDUE TASKS
    # ---------------------------------

    st.subheader("🔴 Overdue Tasks")

    if overdue_tasks:

        display_planner_tasks(overdue_tasks)

    else:

        st.success("No overdue tasks!")

    st.divider()

    # ---------------------------------
    # TODAY'S TASKS
    # ---------------------------------

    st.subheader("🟡 Today's Tasks")

    if today_tasks:

        display_planner_tasks(today_tasks)

    else:

        st.info("No pending tasks for today.")

    st.divider()

    # ---------------------------------
    # UPCOMING TASKS
    # ---------------------------------

    st.subheader("🟢 Upcoming Tasks")

    if upcoming_tasks:

        display_planner_tasks(upcoming_tasks)

    else:

        st.info("No upcoming tasks.")

    st.divider()

    # ---------------------------------
    # DAILY PLANNING TIP
    # ---------------------------------

    st.subheader("💡 Daily Planning Tip")

    if overdue_tasks:

        st.warning(
            "You have overdue tasks. "
            "Try prioritising these first."
        )

    elif today_tasks:

        st.info(
            "Focus on completing today's tasks. "
            "Start with the highest-priority task."
        )

    elif upcoming_tasks:

        st.info(
            "You have no tasks due today. "
            "Use some time to prepare for upcoming tasks."
        )

    else:

        st.success(
            "All caught up! You have no pending tasks."
        )



# =====================================
# AI PLANNING ASSISTANT
# =====================================
elif page == "AI Planning Assistant":
    ai_page.render()
# =====================================
# CALENDAR
# =====================================

elif page == "Calendar":

    st.title("📅 Calendar")

    st.write(
        "View and manage your tasks, reminders "
        "and routines for any selected date."
    )

    # ---------------------------------
    # CALENDAR SESSION STATE
    # ---------------------------------

    if "calendar_selected_date" not in st.session_state:

        st.session_state.calendar_selected_date = today

    if "calendar_display_month" not in st.session_state:

        st.session_state.calendar_display_month = today.replace(day=1)

    displayed_month = st.session_state.calendar_display_month

    # ---------------------------------
    # MONTH NAVIGATION
    # ---------------------------------

    col1, col2, col3 = st.columns([1, 4, 1])

    with col1:

        if st.button("◀ Previous"):

            if displayed_month.month == 1:

                new_month = date(
                    displayed_month.year - 1,
                    12,
                    1
                )

            else:

                new_month = date(
                    displayed_month.year,
                    displayed_month.month - 1,
                    1
                )

            st.session_state.calendar_display_month = new_month

            st.session_state.calendar_selected_date = new_month

            st.rerun()

    with col2:

        st.markdown(
            f"<h3 style='text-align:center'>"
            f"{displayed_month.strftime('%B %Y')}"
            f"</h3>",
            unsafe_allow_html=True
        )

    with col3:

        if st.button("Next ▶"):

            if displayed_month.month == 12:

                new_month = date(
                    displayed_month.year + 1,
                    1,
                    1
                )

            else:

                new_month = date(
                    displayed_month.year,
                    displayed_month.month + 1,
                    1
                )

            st.session_state.calendar_display_month = new_month

            st.session_state.calendar_selected_date = new_month

            st.rerun()

    # ---------------------------------
    # FETCH DATABASE INFORMATION
    # ---------------------------------

    tasks = database.get_tasks()
    reminders = database.get_reminders()
    routines = database.get_routines()

    # ---------------------------------
    # WEEKDAY HEADINGS
    # ---------------------------------

    weekdays = [
        "Monday",
        "Tuesday",
        "Wednesday",
        "Thursday",
        "Friday",
        "Saturday",
        "Sunday"
    ]

    weekday_columns = st.columns(7)

    for index, weekday in enumerate(weekdays):

        with weekday_columns[index]:

            st.markdown(
                f"<div style='text-align:center'>"
                f"**{weekday[:3]}**"
                f"</div>",
                unsafe_allow_html=True
            )

    # ---------------------------------
    # MONTHLY CALENDAR
    # ---------------------------------

    month_weeks = calendar.monthcalendar(
        displayed_month.year,
        displayed_month.month
    )

    for week_index, week in enumerate(month_weeks):

        day_columns = st.columns(7)

        for day_index, day_number in enumerate(week):

            with day_columns[day_index]:

                if day_number == 0:

                    st.write(" ")

                else:

                    current_date = date(
                        displayed_month.year,
                        displayed_month.month,
                        day_number
                    )

                    current_date_string = current_date.strftime(
                        "%Y-%m-%d"
                    )

                    selected = (
                        current_date
                        == st.session_state.calendar_selected_date
                    )

                    has_tasks = any(
                        task[2] == current_date_string
                        for task in tasks
                    )

                    has_reminders = any(
                        reminder[2] == current_date_string
                        for reminder in reminders
                    )

                    day_name = current_date.strftime("%A")

                    has_routines = any(
                        day_name in get_routine_days(routine)
                        for routine in routines
                    )

                    if selected:

                        button_label = f"📍 {day_number}"

                    else:

                        button_label = str(day_number)

                    if st.button(
                        button_label,
                        key=(
                            f"calendar_{displayed_month.year}_"
                            f"{displayed_month.month}_"
                            f"{week_index}_{day_number}"
                        ),
                        use_container_width=True
                    ):

                        st.session_state.calendar_selected_date = current_date

                        st.rerun()

                    indicators = ""

                    if has_tasks:
                        indicators += "📝 "

                    if has_reminders:
                        indicators += "⏰ "

                    if has_routines:
                        indicators += "🔁"

                    if indicators:
                        st.caption(indicators)

    st.divider()

    # ---------------------------------
    # SELECTED DATE
    # ---------------------------------

    selected_date = st.session_state.calendar_selected_date

    selected_date_string = selected_date.strftime("%Y-%m-%d")

    selected_day_name = selected_date.strftime("%A")

    st.subheader(
        f"📌 {selected_date.strftime('%A, %d %B %Y')}"
    )

    # ---------------------------------
    # FILTER INFORMATION FOR SELECTED DATE
    # ---------------------------------

    date_tasks = [
        task for task in tasks
        if task[2] == selected_date_string
    ]

    date_reminders = [
        reminder for reminder in reminders
        if reminder[2] == selected_date_string
    ]

    date_routines = [
        routine for routine in routines
        if selected_day_name in get_routine_days(routine)
    ]

    # ---------------------------------
    # DAILY SUMMARY
    # ---------------------------------

    completed_tasks = sum(
        1 for task in date_tasks
        if task[3] == 1
    )

    pending_tasks = len(date_tasks) - completed_tasks

    completed_reminders = sum(
        1 for reminder in date_reminders
        if reminder[4] == 1
    )

    pending_reminders = (
        len(date_reminders) - completed_reminders
    )

    completed_routines = sum(
        1 for routine in date_routines
        if database.get_routine_status(
            routine[0],
            selected_date_string
        )
    )

    pending_routines = (
        len(date_routines) - completed_routines
    )

    col1, col2, col3 = st.columns(3)

    col1.metric(
        "Total Tasks",
        len(date_tasks)
    )

    col2.metric(
        "Total Reminders",
        len(date_reminders)
    )

    col3.metric(
        "Scheduled Routines",
        len(date_routines)
    )

    st.divider()

    # ---------------------------------
    # TASKS FOR SELECTED DATE
    # ---------------------------------

    st.subheader("📝 Tasks")

    if date_tasks:

        for task in date_tasks:

            task_id = task[0]

            col1, col2, col3 = st.columns([5, 2, 1])

            with col1:

                completed = task[3] == 1

                new_status = st.checkbox(
                    task[1],
                    value=completed,
                    key=(
                        f"calendar_task_{task_id}_"
                        f"{selected_date_string}"
                    )
                )

                if new_status != completed:

                    database.update_task(
                        task_id,
                        new_status
                    )

                    st.rerun()

            with col2:

                st.write(f"Priority: {task[5]}")

                st.caption(
                    get_status_text(task[3])
                )

            with col3:

                if st.button(
                    "🗑️",
                    key=(
                        f"calendar_delete_task_{task_id}_"
                        f"{selected_date_string}"
                    ),
                    help="Delete this task"
                ):

                    database.delete_task(task_id)

                    st.rerun()

    else:

        st.info("No tasks scheduled for this date.")

    st.divider()

    # ---------------------------------
    # REMINDERS FOR SELECTED DATE
    # ---------------------------------

    st.subheader("⏰ Reminders")

    if date_reminders:

        sorted_reminders = sorted(
            date_reminders,
            key=lambda reminder: reminder[3]
        )

        for reminder in sorted_reminders:

            reminder_id = reminder[0]

            col1, col2, col3 = st.columns([5, 2, 1])

            with col1:

                completed = reminder[4] == 1

                new_status = st.checkbox(
                    reminder[1],
                    value=completed,
                    key=(
                        f"calendar_reminder_{reminder_id}_"
                        f"{selected_date_string}"
                    )
                )

                if new_status != completed:

                    database.update_reminder(
                        reminder_id,
                        new_status
                    )

                    st.rerun()

            with col2:

                st.write(f"Time: {reminder[3]}")

                st.caption(
                    get_status_text(reminder[4])
                )

            with col3:

                if st.button(
                    "🗑️",
                    key=(
                        f"calendar_delete_reminder_{reminder_id}_"
                        f"{selected_date_string}"
                    ),
                    help="Delete this reminder"
                ):

                    database.delete_reminder(reminder_id)

                    st.rerun()

    else:

        st.info("No reminders scheduled for this date.")

    st.divider()

    # ---------------------------------
    # ROUTINES FOR SELECTED DATE
    # ---------------------------------

    st.subheader("🔁 Routines")

    if date_routines:

        for routine in date_routines:

            routine_id = routine[0]

            routine_status = database.get_routine_status(
                routine_id,
                selected_date_string
            )

            completed = bool(routine_status)

            col1, col2 = st.columns([5, 2])

            with col1:

                new_status = st.checkbox(
                    routine[1],
                    value=completed,
                    key=(
                        f"calendar_routine_{routine_id}_"
                        f"{selected_date_string}"
                    )
                )

                if new_status != completed:

                    database.update_routine_status(
                        routine_id,
                        selected_date_string,
                        new_status
                    )

                    st.rerun()

            with col2:

                st.write(f"Time: {routine[2]}")

                st.caption(
                    get_status_text(completed)
                )

    else:

        st.info("No routines scheduled for this date.")

    st.divider()

    # ---------------------------------
    # DAILY COMPLETION SUMMARY
    # ---------------------------------

    st.subheader("📊 Daily Completion Summary")

    col1, col2, col3 = st.columns(3)

    with col1:

        st.write("**Tasks**")

        if date_tasks:

            st.progress(
                completed_tasks / len(date_tasks)
            )

            st.write(
                f"{completed_tasks} of "
                f"{len(date_tasks)} completed"
            )

            st.caption(
                f"{pending_tasks} pending"
            )

        else:

            st.write("No tasks to complete.")

    with col2:

        st.write("**Reminders**")

        if date_reminders:

            st.progress(
                completed_reminders / len(date_reminders)
            )

            st.write(
                f"{completed_reminders} of "
                f"{len(date_reminders)} completed"
            )

            st.caption(
                f"{pending_reminders} pending"
            )

        else:

            st.write("No reminders to complete.")

    with col3:

        st.write("**Routines**")

        if date_routines:

            st.progress(
                completed_routines / len(date_routines)
            )

            st.write(
                f"{completed_routines} of "
                f"{len(date_routines)} completed"
            )

            st.caption(
                f"{pending_routines} pending"
            )

        else:

            st.write("No routines to complete.")


# =====================================
# PROGRESS
# =====================================

elif page == "Progress":

    st.title("📈 Progress")

    st.write(
        "Track your task completion and routine consistency."
    )

    tasks = database.get_tasks()

    total_tasks = len(tasks)

    completed_tasks = sum(
        1 for task in tasks
        if task[3] == 1
    )

    pending_tasks = total_tasks - completed_tasks

    # ---------------------------------
    # OVERALL TASK PROGRESS
    # ---------------------------------

    st.subheader("Overall Task Progress")

    col1, col2, col3 = st.columns(3)

    col1.metric("Total Tasks", total_tasks)
    col2.metric("Completed", completed_tasks)
    col3.metric("Pending", pending_tasks)

    if total_tasks > 0:

        st.progress(
            completed_tasks / total_tasks
        )

        st.write(
            f"{completed_tasks} out of "
            f"{total_tasks} tasks completed."
        )

    else:

        st.info("Add tasks to start tracking your progress.")

    st.divider()

    # ---------------------------------
    # PRIORITY-WISE PROGRESS
    # ---------------------------------

    st.subheader("Priority-wise Progress")

    priorities = ["High", "Medium", "Low"]

    for priority in priorities:

        priority_tasks = [
            task for task in tasks
            if task[5] == priority
        ]

        priority_total = len(priority_tasks)

        priority_completed = sum(
            1 for task in priority_tasks
            if task[3] == 1
        )

        st.write(f"**{priority} Priority**")

        if priority_total > 0:

            st.progress(
                priority_completed / priority_total
            )

            st.write(
                f"{priority_completed} of "
                f"{priority_total} completed"
            )

        else:

            st.write("No tasks in this category.")

    st.divider()

    # ---------------------------------
    # TODAY'S ROUTINE PROGRESS
    # ---------------------------------

    st.subheader("Today's Routine Progress")

    routines = database.get_routines()

    today_routines = [
        routine for routine in routines
        if today.strftime("%A") in get_routine_days(routine)
    ]

    completed_routines = 0

    for routine in today_routines:

        routine_status = database.get_routine_status(
            routine[0],
            today_string
        )

        if routine_status:
            completed_routines += 1

    total_routines = len(today_routines)

    col1, col2 = st.columns(2)

    col1.metric("Scheduled Routines", total_routines)

    col2.metric("Completed Routines", completed_routines)

    if total_routines > 0:

        st.progress(
            completed_routines / total_routines
        )

        st.write(
            f"{completed_routines} of "
            f"{total_routines} routines completed today."
        )

    else:

        st.info("No routines scheduled for today.")

    st.divider()

    # ---------------------------------
    # WEEKLY PROGRESS
    # ---------------------------------

    st.subheader("📅 Weekly Progress")

    week_start = today - timedelta(days=today.weekday())

    week_end = week_start + timedelta(days=6)

    week_start_string = week_start.strftime("%Y-%m-%d")

    week_end_string = week_end.strftime("%Y-%m-%d")

    st.write(
        f"Week: {week_start_string} to {week_end_string}"
    )

    weekly_task_data = database.get_completed_tasks(
        week_start_string,
        week_end_string
    )

    weekly_routine_data = database.get_completed_routines(
        week_start_string,
        week_end_string
    )

    weekly_task_total = sum(
        item[1] for item in weekly_task_data
    )

    weekly_routine_total = sum(
        item[1] for item in weekly_routine_data
    )

    col1, col2 = st.columns(2)

    with col1:

        st.write("**Tasks Completed This Week**")

        st.metric(
            "Completed Tasks",
            weekly_task_total
        )

    with col2:

        st.write("**Routines Completed This Week**")

        st.metric(
            "Completed Routines",
            weekly_routine_total
        )

    st.divider()

    st.subheader("💡 Keep Going!")

    st.info(
        "Small steps every day lead to big improvements. "
        "Keep completing your tasks and maintaining your routines!"
    )

    st.divider()

    # ---------------------------------
    # DATABASE BACKUP
    # ---------------------------------

    st.subheader("💾 Database Backup")

    st.write(
        "Download a backup of all your saved application data."
    )

    backup_connection = database.connect_db()

    backup_data = backup_connection.serialize()

    backup_connection.close()

    st.download_button(
        label="⬇️ Download Database Backup",
        data=backup_data,
        file_name="daily_companion_backup.db",
        mime="application/octet-stream"
    )

    st.divider()

    # =====================================
    # CSV DATA EXPORT
    # =====================================

    st.subheader("📂 Export Your Data")

    st.write(
        "Download your tasks, reminders and routines "
        "as CSV files that can be opened in Excel."
    )

    # ---------------------------------
    # EXPORT TASKS
    # ---------------------------------

    export_tasks = database.get_tasks()

    task_file = io.StringIO(newline="")

    task_writer = csv.writer(task_file)

    task_writer.writerow([
        "Task ID",
        "Title",
        "Due Date",
        "Status",
        "Completed Date",
        "Priority"
    ])

    for task in export_tasks:

        task_writer.writerow([
            task[0],
            task[1],
            task[2],
            "Completed" if task[3] else "Pending",
            task[4] if task[4] else "",
            task[5]
        ])

    st.download_button(
        label="⬇️ Export Tasks",
        data=task_file.getvalue().encode("utf-8-sig"),
        file_name="my_tasks.csv",
        mime="text/csv"
    )

    # ---------------------------------
    # EXPORT REMINDERS
    # ---------------------------------

    export_reminders = database.get_reminders()

    reminder_file = io.StringIO(newline="")

    reminder_writer = csv.writer(reminder_file)

    reminder_writer.writerow([
        "Reminder ID",
        "Title",
        "Date",
        "Time",
        "Status"
    ])

    for reminder in export_reminders:

        reminder_writer.writerow([
            reminder[0],
            reminder[1],
            reminder[2],
            reminder[3],
            "Completed" if reminder[4] else "Pending"
        ])

    st.download_button(
        label="⬇️ Export Reminders",
        data=reminder_file.getvalue().encode("utf-8-sig"),
        file_name="my_reminders.csv",
        mime="text/csv"
    )

    # ---------------------------------
    # EXPORT ROUTINES
    # ---------------------------------

    export_routines = database.get_routines()

    routine_file = io.StringIO(newline="")

    routine_writer = csv.writer(routine_file)

    routine_writer.writerow([
        "Routine ID",
        "Title",
        "Time",
        "Scheduled Days"
    ])

    for routine in export_routines:

        routine_writer.writerow([
            routine[0],
            routine[1],
            routine[2],
            routine[3]
        ])

    st.download_button(
        label="⬇️ Export Routines",
        data=routine_file.getvalue().encode("utf-8-sig"),
        file_name="my_routines.csv",
        mime="text/csv"
    )
