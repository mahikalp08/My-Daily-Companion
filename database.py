
import os
import sqlite3
from datetime import date


# =====================================
# DATABASE CONNECTION
# =====================================

def connect_db():
    """Open the current visitor's own database file.

    The app stores the file name in st.session_state after login, so each
    workspace gets a separate SQLite file. Falls back to the default file
    when run outside Streamlit.
    """
    path = "daily_companion.db"
    try:
        import streamlit as st
        path = st.session_state.get("db_file", path)
    except Exception:
        pass

    folder = os.path.dirname(path)
    if folder:
        os.makedirs(folder, exist_ok=True)

    return sqlite3.connect(path)


# =====================================
# TASK MANAGEMENT
# =====================================

def create_table():
    connection = connect_db()
    cursor = connection.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS tasks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            due_date TEXT,
            completed INTEGER DEFAULT 0,
            completed_date TEXT
        )
    """)

    # Safely upgrade an existing database
    cursor.execute("PRAGMA table_info(tasks)")
    columns = [column[1] for column in cursor.fetchall()]

    if "completed_date" not in columns:
        cursor.execute(
            "ALTER TABLE tasks ADD COLUMN completed_date TEXT"
        )
    if "priority" not in columns:
        cursor.execute(
            "ALTER TABLE tasks ADD COLUMN priority TEXT DEFAULT 'Medium'"
        )
    connection.commit()
    connection.close()


def add_task(title, due_date, priority="Medium"):
    connection = connect_db()
    cursor = connection.cursor()

    cursor.execute("""
        INSERT INTO tasks (title, due_date, priority)
        VALUES (?, ?, ?)
    """, (title, due_date, priority))

    connection.commit()
    connection.close()


def get_tasks():
    connection = connect_db()
    cursor = connection.cursor()

    cursor.execute("SELECT * FROM tasks ORDER BY id DESC")
    tasks = cursor.fetchall()

    connection.close()
    return tasks


def update_task(task_id, completed):
    connection = connect_db()
    cursor = connection.cursor()

    if completed:
        completed_date = date.today().strftime("%Y-%m-%d")
    else:
        completed_date = None

    cursor.execute("""
        UPDATE tasks
        SET completed = ?, completed_date = ?
        WHERE id = ?
    """, (int(completed), completed_date, task_id))

    connection.commit()
    connection.close()


def delete_task(task_id):
    connection = connect_db()
    cursor = connection.cursor()

    cursor.execute(
        "DELETE FROM tasks WHERE id = ?",
        (task_id,)
    )

    connection.commit()
    connection.close()


# =====================================
# REMINDER MANAGEMENT
# =====================================

def create_reminders_table():
    connection = connect_db()
    cursor = connection.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS reminders (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            reminder_date TEXT NOT NULL,
            reminder_time TEXT NOT NULL,
            completed INTEGER DEFAULT 0
        )
    """)

    connection.commit()
    connection.close()


def add_reminder(title, reminder_date, reminder_time):
    connection = connect_db()
    cursor = connection.cursor()

    cursor.execute("""
        INSERT INTO reminders
        (title, reminder_date, reminder_time)
        VALUES (?, ?, ?)
    """, (title, reminder_date, reminder_time))

    connection.commit()
    connection.close()


def get_reminders():
    connection = connect_db()
    cursor = connection.cursor()

    cursor.execute("""
        SELECT * FROM reminders
        ORDER BY reminder_date, reminder_time
    """)

    reminders = cursor.fetchall()

    connection.close()
    return reminders


def update_reminder(reminder_id, completed):
    connection = connect_db()
    cursor = connection.cursor()

    cursor.execute("""
        UPDATE reminders
        SET completed = ?
        WHERE id = ?
    """, (int(completed), reminder_id))

    connection.commit()
    connection.close()


def delete_reminder(reminder_id):
    connection = connect_db()
    cursor = connection.cursor()

    cursor.execute(
        "DELETE FROM reminders WHERE id = ?",
        (reminder_id,)
    )

    connection.commit()
    connection.close()


# =====================================
# DAILY ROUTINE MANAGEMENT
# =====================================

def create_routine_tables():
    connection = connect_db()
    cursor = connection.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS routines (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            routine_time TEXT NOT NULL,
            repeat_days TEXT NOT NULL
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS routine_history (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            routine_id INTEGER NOT NULL,
            completed_date TEXT NOT NULL,
            completed INTEGER DEFAULT 0,
            UNIQUE(routine_id, completed_date)
        )
    """)

    connection.commit()
    connection.close()


def add_routine(title, routine_time, repeat_days):
    connection = connect_db()
    cursor = connection.cursor()

    cursor.execute("""
        INSERT INTO routines
        (title, routine_time, repeat_days)
        VALUES (?, ?, ?)
    """, (title, routine_time, ",".join(repeat_days)))

    connection.commit()
    connection.close()


def get_routines():
    connection = connect_db()
    cursor = connection.cursor()

    cursor.execute("""
        SELECT * FROM routines
        ORDER BY routine_time
    """)

    routines = cursor.fetchall()

    connection.close()
    return routines


def get_routine_status(routine_id, today):
    connection = connect_db()
    cursor = connection.cursor()

    cursor.execute("""
        SELECT completed FROM routine_history
        WHERE routine_id = ? AND completed_date = ?
    """, (routine_id, today))

    result = cursor.fetchone()

    connection.close()

    if result is None:
        return 0

    return result[0]


def update_routine_status(routine_id, today, completed):
    connection = connect_db()
    cursor = connection.cursor()

    cursor.execute("""
        INSERT INTO routine_history
        (routine_id, completed_date, completed)
        VALUES (?, ?, ?)
        ON CONFLICT(routine_id, completed_date)
        DO UPDATE SET completed = excluded.completed
    """, (routine_id, today, int(completed)))

    connection.commit()
    connection.close()


def delete_routine(routine_id):
    connection = connect_db()
    cursor = connection.cursor()

    cursor.execute(
        "DELETE FROM routine_history WHERE routine_id = ?",
        (routine_id,)
    )

    cursor.execute(
        "DELETE FROM routines WHERE id = ?",
        (routine_id,)
    )

    connection.commit()
    connection.close()


# =====================================
# PROGRESS TRACKING
# =====================================

def get_completed_tasks(start_date, end_date):
    connection = connect_db()
    cursor = connection.cursor()

    cursor.execute("""
        SELECT completed_date, COUNT(*)
        FROM tasks
        WHERE completed = 1
        AND completed_date BETWEEN ? AND ?
        GROUP BY completed_date
        ORDER BY completed_date
    """, (start_date, end_date))

    results = cursor.fetchall()

    connection.close()
    return results


def get_completed_routines(start_date, end_date):
    connection = connect_db()
    cursor = connection.cursor()

    cursor.execute("""
        SELECT completed_date, COUNT(*)
        FROM routine_history
        WHERE completed = 1
        AND completed_date BETWEEN ? AND ?
        GROUP BY completed_date
        ORDER BY completed_date
    """, (start_date, end_date))

    results = cursor.fetchall()

    connection.close()
    return results
