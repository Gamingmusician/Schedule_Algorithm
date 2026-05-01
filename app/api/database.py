"""
api/database.py
---------------
SQLite connection management.

  * get_raw_connection()  — one-off connection (startup / scripts)
  * get_db()              — FastAPI dependency; yields a connection per request
  * init_db()             — creates all tables if they don't exist
"""

import os
import sqlite3
from typing import Generator

# Keep the DB file next to the original schedule.db location.
_HERE = os.path.dirname(os.path.abspath(__file__))
DB_FILE = os.path.join(_HERE, "..", "schedule.db")


def get_raw_connection(path: str = DB_FILE) -> sqlite3.Connection:
    """Return a plain sqlite3 connection (caller is responsible for closing)."""
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def get_db() -> Generator[sqlite3.Connection, None, None]:
    """
    FastAPI dependency — yields one connection per request, then closes it.

    Usage in a route:
        from .database import get_db
        from fastapi import Depends

        @router.get("/example")
        def example(db: sqlite3.Connection = Depends(get_db)):
            ...
    """
    conn = get_raw_connection()
    try:
        yield conn
    finally:
        conn.close()


def init_db(conn: sqlite3.Connection) -> None:
    """Create all tables if they don't already exist."""
    cur = conn.cursor()

    cur.execute("""
    CREATE TABLE IF NOT EXISTS courses (
        id          INTEGER PRIMARY KEY,
        title       TEXT    NOT NULL,
        course_code TEXT    NOT NULL
    );
    """)

    cur.execute("""
    CREATE TABLE IF NOT EXISTS periods (
        id          INTEGER PRIMARY KEY,
        course_id   INTEGER NOT NULL,
        period_code TEXT    NOT NULL,
        FOREIGN KEY(course_id) REFERENCES courses(id) ON DELETE CASCADE
    );
    """)

    cur.execute("""
    CREATE TABLE IF NOT EXISTS times (
        id          INTEGER PRIMARY KEY,
        period_id   INTEGER NOT NULL,
        days        TEXT,
        time_start  TEXT,
        time_end    TEXT,
        location    TEXT,
        instructor  TEXT,
        class_type  TEXT DEFAULT '',
        FOREIGN KEY(period_id) REFERENCES periods(id) ON DELETE CASCADE
    );
    """)

    cur.execute("""
    CREATE TABLE IF NOT EXISTS time_blocks (
        id          INTEGER PRIMARY KEY,
        block_id    TEXT    NOT NULL,
        days        TEXT    NOT NULL,
        time_start  TEXT    NOT NULL,
        time_end    TEXT    NOT NULL,
        penalty     INTEGER NOT NULL,
        name        TEXT
    );
    """)

    cur.execute("""
    CREATE TABLE IF NOT EXISTS class_type_preferences (
        id        INTEGER PRIMARY KEY,
        type_name TEXT    UNIQUE NOT NULL,
        score     INTEGER NOT NULL
    );
    """)

    cur.execute("""
    CREATE TABLE IF NOT EXISTS professor_preferences (
        id             INTEGER PRIMARY KEY,
        professor_name TEXT    UNIQUE NOT NULL,
        score          INTEGER NOT NULL
    );
    """)

    cur.execute("""
    CREATE TABLE IF NOT EXISTS professor_class_preferences (
        id             INTEGER PRIMARY KEY,
        professor_name TEXT    NOT NULL,
        course_id      TEXT    NOT NULL,
        score          INTEGER NOT NULL,
        UNIQUE(professor_name, course_id)
    );
    """)

    cur.execute("""
    CREATE TABLE IF NOT EXISTS gap_preferences (
        id             INTEGER PRIMARY KEY,
        duration       INTEGER NOT NULL,
        location_start TEXT    NOT NULL,
        location_end   TEXT    NOT NULL,
        score          INTEGER NOT NULL,
        UNIQUE(duration, location_start, location_end)
    );
    """)

    cur.execute("""
    CREATE TABLE IF NOT EXISTS preference_settings (
        id           INTEGER PRIMARY KEY,
        scoring_mode TEXT    NOT NULL DEFAULT 'basic_exponential'
    );
    """)

    # Migrate existing DBs that pre-date the class_type column
    cur.execute("PRAGMA table_info(times)")
    columns = [col[1] for col in cur.fetchall()]
    if "class_type" not in columns:
        cur.execute("ALTER TABLE times ADD COLUMN class_type TEXT DEFAULT ''")

    conn.commit()