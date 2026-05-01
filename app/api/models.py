"""
api/models.py
-------------
Pure Python domain models — no database, no I/O, no FastAPI.

These are the same classes from the original main.py, extracted so they can
be shared freely between the algorithm service, the CRUD layer, and the API.
"""

from __future__ import annotations

from typing import Dict, List, Optional, Tuple


# ---------------------------------------------------------------------------
# Core domain objects
# ---------------------------------------------------------------------------

class Course:
    def __init__(self, title: str, course_id: str, db_id: Optional[int] = None):
        self.title = title
        self.course_id = course_id
        self.periods: List[Period] = []
        self.db_id = db_id

    def add_period(self, period: Period) -> None:
        self.periods.append(period)
        period.parent_course = self

    def __repr__(self) -> str:
        return f"Course(title={self.title!r}, course_id={self.course_id!r}, periods={len(self.periods)})"


class Period:
    def __init__(self, period_id: str, db_id: Optional[int] = None):
        self.period_id = period_id
        self.db_id = db_id
        self.times: List[Time] = []
        self.parent_course: Optional[Course] = None

    def add_time(self, time: Time) -> None:
        self.times.append(time)

    def __repr__(self) -> str:
        return f"Period(id={self.period_id!r}, times={len(self.times)})"


class Time:
    def __init__(
        self,
        days: List[str],
        time_start: str,
        time_end: str,
        location: str = "",
        instructor: str = "",
        class_type: str = "",
        db_id: Optional[int] = None,
    ):
        self.days = list(days)
        self.time_start = time_start
        self.time_end = time_end
        self.location = location
        self.instructor = instructor
        self.class_type = class_type
        self.db_id = db_id

    def __repr__(self) -> str:
        type_str = f", type={self.class_type!r}" if self.class_type else ""
        return f"Time({self.time_start}-{self.time_end}{type_str})"


class Gap:
    def __init__(
        self,
        time_start: str,
        time_end: str,
        time_length: int,
        location_start: str,
        location_end: str,
        score: int = 0,
        db_id: Optional[int] = None,
    ):
        self.time_start = time_start
        self.time_end = time_end
        self.time_length = time_length
        self.location_start = location_start
        self.location_end = location_end
        self.score = score
        self.db_id = db_id

    def get_signature(self) -> Tuple[int, str, str]:
        return (self.time_length, self.location_start, self.location_end)

    def __repr__(self) -> str:
        return f"Gap({self.time_start}-{self.time_end}, {self.time_length}min, score={self.score})"


class Schedule:
    def __init__(self, score: int = 0):
        self.order: List[Period] = []
        self.gaps: List[Gap] = []
        self.score = score

    def add_period(self, period: Period) -> None:
        self.order.append(period)

    def add_gap(self, gap: Gap) -> None:
        self.gaps.append(gap)

    def __repr__(self) -> str:
        return f"Schedule(periods={len(self.order)}, gaps={len(self.gaps)}, score={self.score})"


class TimeBlock:
    def __init__(
        self,
        block_id: str,
        days: List[str],
        time_start: str,
        time_end: str,
        penalty: int,
        name: str = "",
        db_id: Optional[int] = None,
    ):
        self.block_id = block_id
        self.days = days
        self.time_start = time_start
        self.time_end = time_end
        self.penalty = penalty
        self.name = name if name else self._auto_name()
        self.db_id = db_id

    def _auto_name(self) -> str:
        days_str = ",".join(self.days) if self.days else "Any day"
        return f"{days_str} {self.time_start}-{self.time_end}"


class UserPreferences:
    def __init__(self):
        self.time_blocks: List[TimeBlock] = []
        # class_type -> score
        self.class_type_scores: Dict[str, int] = {}
        # professor -> score (default, all courses)
        self.professor_scores: Dict[str, int] = {}
        # (professor, course_id) -> score
        self.professor_class_specific: Dict[Tuple[str, str], int] = {}
        # gap signature -> score
        self.gap_score_map: Dict[Tuple[int, str, str], int] = {}
        self.scoring_mode: str = "basic_exponential"

    def get_professor_score(self, professor: str, course_id: str) -> int:
        key = (professor, course_id)
        if key in self.professor_class_specific:
            return self.professor_class_specific[key]
        return self.professor_scores.get(professor, 0)

    def get_gap_score(self, gap: Gap) -> int:
        return self.gap_score_map.get(gap.get_signature(), 0)