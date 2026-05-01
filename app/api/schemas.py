"""
api/schemas.py
--------------
Pydantic models for all API request bodies and response shapes.

Naming convention:
  *Create   — body sent by the client to create a resource
  *Update   — body sent by the client to partially update a resource
  *Response — body returned by the API
"""

from typing import Dict, List, Optional, Tuple

from pydantic import BaseModel, Field


# ---------------------------------------------------------------------------
# Time
# ---------------------------------------------------------------------------

class TimeCreate(BaseModel):
    days: List[str] = Field(default_factory=list, example=["Mon", "Wed"])
    time_start: str = Field("", example="09:00")
    time_end:   str = Field("", example="10:15")
    location:   str = Field("", example="Sanford Hall 101")
    instructor: str = Field("", example="John Smith")
    class_type: str = Field("", example="In-Person")  # "In-Person" | "Online" | "Hybrid"


class TimeUpdate(BaseModel):
    days:       Optional[List[str]] = None
    time_start: Optional[str]       = None
    time_end:   Optional[str]       = None
    location:   Optional[str]       = None
    instructor: Optional[str]       = None
    class_type: Optional[str]       = None


class TimeResponse(BaseModel):
    db_id:      Optional[int] = None
    days:       List[str]
    time_start: str
    time_end:   str
    location:   str
    instructor: str
    class_type: str


# ---------------------------------------------------------------------------
# Period / Section
# ---------------------------------------------------------------------------

class PeriodCreate(BaseModel):
    period_id: str = Field(..., example="CS101-A")
    times: List[TimeCreate] = Field(default_factory=list)


class PeriodUpdate(BaseModel):
    period_id: Optional[str] = None


class PeriodResponse(BaseModel):
    db_id:     Optional[int] = None
    period_id: str
    times:     List[TimeResponse]


# ---------------------------------------------------------------------------
# Course
# ---------------------------------------------------------------------------

class CourseCreate(BaseModel):
    title:     str = Field(..., example="Introduction to Computer Science")
    course_id: str = Field(..., example="CS101", unique=True)
    periods:   List[PeriodCreate] = Field(default_factory=list)


class CourseUpdate(BaseModel):
    title:     Optional[str] = None
    course_id: Optional[str] = None


class CourseResponse(BaseModel):
    db_id:     Optional[int] = None
    title:     str
    course_id: str
    periods:   List[PeriodResponse]


# ---------------------------------------------------------------------------
# Gap
# ---------------------------------------------------------------------------

class GapResponse(BaseModel):
    time_start:     str
    time_end:       str
    time_length:    int   # minutes
    location_start: str
    location_end:   str
    score:          int


# ---------------------------------------------------------------------------
# Schedule
# ---------------------------------------------------------------------------

class ScheduleResponse(BaseModel):
    rank:    int                  # 1-based ranking position
    score:   int
    periods: List[PeriodResponse]
    gaps:    List[GapResponse]


class GenerateSchedulesResponse(BaseModel):
    total:     int
    schedules: List[ScheduleResponse]


# ---------------------------------------------------------------------------
# Preferences — Time Blocks
# ---------------------------------------------------------------------------

class TimeBlockCreate(BaseModel):
    block_id:   str       = Field(..., example="block_1")
    days:       List[str] = Field(default_factory=list, example=["Mon", "Wed"])
    time_start: str       = Field(..., example="12:00")
    time_end:   str       = Field(..., example="13:00")
    penalty:    int       = Field(..., example=-4, description="Negative int; how much to penalise schedules that hit this block")
    name:       str       = Field("", example="Lunch break")


class TimeBlockResponse(BaseModel):
    db_id:      Optional[int] = None
    block_id:   str
    days:       List[str]
    time_start: str
    time_end:   str
    penalty:    int
    name:       str


# ---------------------------------------------------------------------------
# Preferences — Scoring
# ---------------------------------------------------------------------------

VALID_SCORING_MODES = {
    "basic_linear",
    "basic_exponential",
    "scale_1_5",
    "scale_0_10",
    "scale_neg10_10",
}

class ScoringModeUpdate(BaseModel):
    scoring_mode: str = Field(..., example="basic_exponential")


# ---------------------------------------------------------------------------
# Preferences — Class Types
# ---------------------------------------------------------------------------

class ClassTypeScoreUpdate(BaseModel):
    """Map of class type -> score, e.g. {"In-Person": 2, "Online": -1}"""
    scores: Dict[str, int] = Field(
        ...,
        example={"In-Person": 2, "Online": -1, "Hybrid": 0}
    )


# ---------------------------------------------------------------------------
# Preferences — Professors
# ---------------------------------------------------------------------------

class ProfessorScoreCreate(BaseModel):
    professor: str = Field(..., example="Dr. Smith")
    score:     int = Field(..., example=4)
    # Optional: restrict this preference to one specific course
    course_id: Optional[str] = Field(None, example="CS101")


class ProfessorScoreResponse(BaseModel):
    professor: str
    score:     int
    course_id: Optional[str] = None   # None means "applies to all courses"


# ---------------------------------------------------------------------------
# Preferences — Gaps
# ---------------------------------------------------------------------------

class GapScoreUpdate(BaseModel):
    """
    Update the score for a specific gap signature.
    Signature = (duration_minutes, location_start, location_end).
    """
    duration:       int = Field(..., example=60)
    location_start: str = Field(..., example="Sanford Hall 101")
    location_end:   str = Field(..., example="Anne Belk Hall 220")
    score:          int = Field(..., example=2)


# ---------------------------------------------------------------------------
# Full preferences snapshot (GET /preferences)
# ---------------------------------------------------------------------------

class PreferencesResponse(BaseModel):
    scoring_mode:              str
    time_blocks:               List[TimeBlockResponse]
    class_type_scores:         Dict[str, int]
    professor_scores:          List[ProfessorScoreResponse]
    gap_score_map:             List[GapScoreUpdate]   # reuse same shape for output