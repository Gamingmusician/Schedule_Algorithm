"""
api/services/crud.py
---------------------
All database read / write helpers.

Every function takes a sqlite3.Connection as its first argument.
No FastAPI imports here — this layer is framework-agnostic.
"""

from __future__ import annotations

import sqlite3
from typing import List, Optional

from ..models import (
    Course, Period, Time,
    TimeBlock, UserPreferences,
)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _serialize_days(days: List[str]) -> str:
    return ",".join(days)


def _deserialize_days(raw: str) -> List[str]:
    if not raw:
        return []
    return [p for p in raw.split(",") if p]


# ---------------------------------------------------------------------------
# Courses
# ---------------------------------------------------------------------------

def load_all_courses(conn: sqlite3.Connection) -> List[Course]:
    cur = conn.cursor()
    cur.execute("SELECT id, title, course_code FROM courses ORDER BY id")
    courses: List[Course] = []

    for crow in cur.fetchall():
        course = Course(title=crow["title"], course_id=crow["course_code"], db_id=crow["id"])

        cur.execute(
            "SELECT id, period_code FROM periods WHERE course_id=? ORDER BY id",
            (crow["id"],),
        )
        for prow in cur.fetchall():
            period = Period(period_id=prow["period_code"], db_id=prow["id"])

            cur.execute(
                "SELECT id, days, time_start, time_end, location, instructor, class_type "
                "FROM times WHERE period_id=? ORDER BY id",
                (prow["id"],),
            )
            for trow in cur.fetchall():
                time = Time(
                    days=_deserialize_days(trow["days"] or ""),
                    time_start=trow["time_start"] or "",
                    time_end=trow["time_end"] or "",
                    location=trow["location"] or "",
                    instructor=trow["instructor"] or "",
                    class_type=trow["class_type"] or "",
                    db_id=trow["id"],
                )
                period.add_time(time)

            course.add_period(period)
        courses.append(course)
    return courses


def get_course_by_db_id(conn: sqlite3.Connection, db_id: int) -> Optional[Course]:
    courses = load_all_courses(conn)
    return next((c for c in courses if c.db_id == db_id), None)


def save_course(conn: sqlite3.Connection, course: Course) -> Course:
    cur = conn.cursor()
    if course.db_id is None:
        cur.execute(
            "INSERT INTO courses (title, course_code) VALUES (?, ?)",
            (course.title, course.course_id),
        )
        course.db_id = cur.lastrowid
    else:
        cur.execute(
            "UPDATE courses SET title=?, course_code=? WHERE id=?",
            (course.title, course.course_id, course.db_id),
        )
    conn.commit()
    return course


def delete_course(conn: sqlite3.Connection, course: Course) -> None:
    if course.db_id is None:
        return
    conn.execute("DELETE FROM courses WHERE id=?", (course.db_id,))
    conn.commit()
    course.db_id = None


# ---------------------------------------------------------------------------
# Periods
# ---------------------------------------------------------------------------

def save_period(conn: sqlite3.Connection, course: Course, period: Period) -> Period:
    cur = conn.cursor()
    if period.db_id is None:
        cur.execute(
            "INSERT INTO periods (course_id, period_code) VALUES (?, ?)",
            (course.db_id, period.period_id),
        )
        period.db_id = cur.lastrowid
    else:
        cur.execute(
            "UPDATE periods SET period_code=? WHERE id=?",
            (period.period_id, period.db_id),
        )
    conn.commit()
    for time in period.times:
        save_time(conn, period, time)
    return period


def delete_period(conn: sqlite3.Connection, period: Period) -> None:
    if period.db_id is None:
        return
    conn.execute("DELETE FROM periods WHERE id=?", (period.db_id,))
    conn.commit()
    period.db_id = None


# ---------------------------------------------------------------------------
# Times
# ---------------------------------------------------------------------------

def save_time(conn: sqlite3.Connection, period: Period, time: Time) -> Time:
    cur = conn.cursor()
    days_str = _serialize_days(time.days)
    if time.db_id is None:
        if period.db_id is None:
            raise ValueError("Cannot insert a Time without a saved parent Period")
        cur.execute(
            "INSERT INTO times (period_id, days, time_start, time_end, location, instructor, class_type) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            (period.db_id, days_str, time.time_start, time.time_end,
             time.location, time.instructor, time.class_type),
        )
        time.db_id = cur.lastrowid
    else:
        cur.execute(
            "UPDATE times SET days=?, time_start=?, time_end=?, location=?, instructor=?, class_type=? "
            "WHERE id=?",
            (days_str, time.time_start, time.time_end,
             time.location, time.instructor, time.class_type, time.db_id),
        )
    conn.commit()
    return time


def delete_time(conn: sqlite3.Connection, time: Time) -> None:
    if time.db_id is None:
        return
    conn.execute("DELETE FROM times WHERE id=?", (time.db_id,))
    conn.commit()
    time.db_id = None


# ---------------------------------------------------------------------------
# Preferences — full load / save
# ---------------------------------------------------------------------------

def load_preferences(conn: sqlite3.Connection) -> UserPreferences:
    cur = conn.cursor()
    prefs = UserPreferences()

    # Scoring mode
    cur.execute("SELECT scoring_mode FROM preference_settings LIMIT 1")
    row = cur.fetchone()
    if row:
        prefs.scoring_mode = row["scoring_mode"]

    # Time blocks
    cur.execute("SELECT * FROM time_blocks ORDER BY id")
    for row in cur.fetchall():
        days = _deserialize_days(row["days"])
        prefs.time_blocks.append(TimeBlock(
            block_id=row["block_id"],
            days=days,
            time_start=row["time_start"],
            time_end=row["time_end"],
            penalty=row["penalty"],
            name=row["name"] or "",
            db_id=row["id"],
        ))

    # Class type preferences
    cur.execute("SELECT type_name, score FROM class_type_preferences")
    for row in cur.fetchall():
        prefs.class_type_scores[row["type_name"]] = row["score"]

    # Professor preferences (default)
    cur.execute("SELECT professor_name, score FROM professor_preferences")
    for row in cur.fetchall():
        prefs.professor_scores[row["professor_name"]] = row["score"]

    # Professor class-specific preferences
    cur.execute("SELECT professor_name, course_id, score FROM professor_class_preferences")
    for row in cur.fetchall():
        prefs.professor_class_specific[(row["professor_name"], row["course_id"])] = row["score"]

    # Gap preferences
    cur.execute("SELECT duration, location_start, location_end, score FROM gap_preferences")
    for row in cur.fetchall():
        prefs.gap_score_map[(row["duration"], row["location_start"], row["location_end"])] = row["score"]

    return prefs


def save_preferences(conn: sqlite3.Connection, prefs: UserPreferences) -> None:
    cur = conn.cursor()

    # Scoring mode
    cur.execute("DELETE FROM preference_settings")
    cur.execute("INSERT INTO preference_settings (scoring_mode) VALUES (?)", (prefs.scoring_mode,))

    # Time blocks
    cur.execute("DELETE FROM time_blocks")
    for tb in prefs.time_blocks:
        cur.execute(
            "INSERT INTO time_blocks (block_id, days, time_start, time_end, penalty, name) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (tb.block_id, _serialize_days(tb.days), tb.time_start, tb.time_end, tb.penalty, tb.name),
        )
        tb.db_id = cur.lastrowid

    # Class type preferences
    cur.execute("DELETE FROM class_type_preferences")
    for ct, score in prefs.class_type_scores.items():
        cur.execute("INSERT INTO class_type_preferences (type_name, score) VALUES (?, ?)", (ct, score))

    # Professor preferences
    cur.execute("DELETE FROM professor_preferences")
    for prof, score in prefs.professor_scores.items():
        cur.execute("INSERT INTO professor_preferences (professor_name, score) VALUES (?, ?)", (prof, score))

    # Professor class-specific preferences
    cur.execute("DELETE FROM professor_class_preferences")
    for (prof, cid), score in prefs.professor_class_specific.items():
        cur.execute(
            "INSERT INTO professor_class_preferences (professor_name, course_id, score) VALUES (?, ?, ?)",
            (prof, cid, score),
        )

    # Gap preferences
    cur.execute("DELETE FROM gap_preferences")
    for (duration, loc_start, loc_end), score in prefs.gap_score_map.items():
        cur.execute(
            "INSERT INTO gap_preferences (duration, location_start, location_end, score) VALUES (?, ?, ?, ?)",
            (duration, loc_start, loc_end, score),
        )

    conn.commit()