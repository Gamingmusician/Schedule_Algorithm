"""
api/services/algorithm.py
--------------------------
Pure schedule-generation and scoring logic.

Zero side effects: no database calls, no print(), no input().
All functions take plain arguments and return plain values.
This file is a direct extraction of the logic from the original main.py.
"""

from __future__ import annotations

import re
from typing import Dict, List, Optional, Tuple

from ..models import Course, Gap, Period, Schedule, Time, TimeBlock, UserPreferences


# ---------------------------------------------------------------------------
# Time utilities
# ---------------------------------------------------------------------------

def _valid_time_format(t: str) -> bool:
    if not t:
        return False
    m = re.fullmatch(r"(\d{1,2}):(\d{2})", t.strip())
    if not m:
        return False
    h, mm = int(m.group(1)), int(m.group(2))
    return 0 <= h <= 23 and 0 <= mm <= 59


def time_to_minutes(time_str: str) -> int:
    """Convert 'HH:MM' to minutes since midnight. Returns 0 for invalid input."""
    if not time_str or not _valid_time_format(time_str):
        return 0
    h, m = map(int, time_str.split(":"))
    return h * 60 + m


def minutes_to_time(minutes: int) -> str:
    return f"{minutes // 60:02d}:{minutes % 60:02d}"


def minutes_to_duration(minutes: int) -> str:
    """90 -> '1:30'"""
    return f"{minutes // 60}:{minutes % 60:02d}"


# ---------------------------------------------------------------------------
# Conflict detection
# ---------------------------------------------------------------------------

def times_conflict(t1: Time, t2: Time) -> bool:
    if not t1.days or not t2.days:
        return False
    if not t1.time_start or not t1.time_end:
        return False
    if not t2.time_start or not t2.time_end:
        return False
    if not (set(t1.days) & set(t2.days)):
        return False
    s1, e1 = time_to_minutes(t1.time_start), time_to_minutes(t1.time_end)
    s2, e2 = time_to_minutes(t2.time_start), time_to_minutes(t2.time_end)
    return s1 < e2 and s2 < e1


def periods_conflict(p1: Period, p2: Period) -> bool:
    return any(times_conflict(t1, t2) for t1 in p1.times for t2 in p2.times)


def is_valid_schedule(periods: List[Period]) -> bool:
    for i in range(len(periods)):
        for j in range(i + 1, len(periods)):
            if periods_conflict(periods[i], periods[j]):
                return False
    return True


# ---------------------------------------------------------------------------
# Gap calculation
# ---------------------------------------------------------------------------

def calculate_gaps(schedule: Schedule) -> None:
    """
    Populate schedule.gaps with Gap objects for every free slot between
    consecutive classes on each day.
    """
    schedule.gaps = []

    times_by_day: Dict[str, List[Tuple[Time, Period]]] = {}
    for period in schedule.order:
        for time in period.times:
            for day in time.days:
                times_by_day.setdefault(day, []).append((time, period))

    for day, tp_list in times_by_day.items():
        tp_list.sort(key=lambda tp: time_to_minutes(tp[0].time_start))
        for i in range(len(tp_list) - 1):
            cur_time, _ = tp_list[i]
            nxt_time, _ = tp_list[i + 1]
            cur_end  = time_to_minutes(cur_time.time_end)
            nxt_start = time_to_minutes(nxt_time.time_start)
            if nxt_start > cur_end:
                schedule.add_gap(Gap(
                    time_start=cur_time.time_end,
                    time_end=nxt_time.time_start,
                    time_length=nxt_start - cur_end,
                    location_start=cur_time.location,
                    location_end=nxt_time.location,
                ))


# ---------------------------------------------------------------------------
# Scoring
# ---------------------------------------------------------------------------

def _overlaps_block(time: Time, block: TimeBlock) -> bool:
    """True when *time* falls inside a TimeBlock (day + time overlap)."""
    if block.days and not any(d in block.days for d in time.days):
        return False
    ts = time_to_minutes(time.time_start)
    te = time_to_minutes(time.time_end)
    bs = time_to_minutes(block.time_start)
    be = time_to_minutes(block.time_end)
    return not (te <= bs or ts >= be)


def calculate_score(schedule: Schedule, prefs: UserPreferences) -> int:
    total = 0

    for period in schedule.order:
        for time in period.times:
            # Time-block penalties
            for block in prefs.time_blocks:
                if _overlaps_block(time, block):
                    total += block.penalty

            # Class-type preference
            total += prefs.class_type_scores.get(time.class_type, 0)

            # Professor preference
            if time.instructor:
                cid = period.parent_course.course_id if period.parent_course else ""
                total += prefs.get_professor_score(time.instructor, cid)

    # Gap preference
    for gap in schedule.gaps:
        total += prefs.get_gap_score(gap)

    return total


def sort_schedules(schedules: List[Schedule], prefs: UserPreferences) -> List[Schedule]:
    for s in schedules:
        s.score = calculate_score(s, prefs)
    return sorted(schedules, key=lambda s: s.score, reverse=True)


# ---------------------------------------------------------------------------
# Gap type discovery
# ---------------------------------------------------------------------------

def discover_gap_types(
    schedules: List[Schedule],
    prefs: UserPreferences,
) -> int:
    """
    Add any unseen gap signatures to prefs.gap_score_map with a default score
    of 0. Returns the number of newly discovered gap types.
    """
    new = 0
    for schedule in schedules:
        for gap in schedule.gaps:
            sig = gap.get_signature()
            if sig not in prefs.gap_score_map:
                prefs.gap_score_map[sig] = 0
                new += 1
    return new


# ---------------------------------------------------------------------------
# Schedule generation (depth-first search)
# ---------------------------------------------------------------------------

def _select(
    results: List[Schedule],
    path: List[Period],
    idx: int,
    courses: List[Course],
) -> None:
    """Recursive DFS — tries every period combination, prunes conflicts early."""
    if path and not is_valid_schedule(path):
        return
    if idx >= len(courses):
        s = Schedule()
        for p in path:
            s.add_period(p)
        results.append(s)
        return
    for period in courses[idx].periods:
        _select(results, path + [period], idx + 1, courses)


def generate_schedules(courses: List[Course]) -> List[Schedule]:
    """
    Return all conflict-free schedules (one period per course).
    Gaps are calculated on every schedule before returning.
    """
    valid_courses = [c for c in courses if c.periods]
    results: List[Schedule] = []
    _select(results, [], 0, valid_courses)
    for s in results:
        calculate_gaps(s)
    return results


# ---------------------------------------------------------------------------
# Scoring word helpers (used by the preference UI on the frontend)
# ---------------------------------------------------------------------------

_LINEAR_MAP = {
    "absolute dislike": -4, "absolutely dislike": -4,
    "strongly dislike": -3, "dislike": -2, "slightly dislike": -1,
    "neutral": 0, "no preference": 0,
    "slightly like": 1, "like": 2, "strongly like": 3,
    "absolute like": 4, "absolutely like": 4,
}

_EXPONENTIAL_MAP = {
    "absolute dislike": -10, "absolutely dislike": -10,
    "strongly dislike": -4, "dislike": -2, "slightly dislike": -1,
    "neutral": 0, "no preference": 0,
    "slightly like": 1, "like": 2, "strongly like": 4,
    "absolute like": 10, "absolutely like": 10,
}


def get_score_labels(mode: str) -> List[Tuple[str, int]]:
    """Return (label, score) pairs for a given scoring mode."""
    if mode == "basic_linear":
        return [(k.title(), v) for k, v in _LINEAR_MAP.items() if "absolutely" not in k]
    if mode == "basic_exponential":
        return [(k.title(), v) for k, v in _EXPONENTIAL_MAP.items() if "absolutely" not in k]
    if mode == "scale_1_5":
        return [(str(i), i) for i in range(1, 6)]
    if mode == "scale_0_10":
        return [(str(i), i) for i in range(0, 11)]
    if mode == "scale_neg10_10":
        return [(str(i), i) for i in range(-10, 11)]
    return get_score_labels("basic_exponential")