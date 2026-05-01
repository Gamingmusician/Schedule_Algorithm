"""
api/routers/schedules.py
-------------------------
Endpoints for schedule generation and retrieval.

Base path: /schedules  (registered in main.py)
"""

import sqlite3

from fastapi import APIRouter, Depends

from ..database import get_db
from ..schemas import GenerateSchedulesResponse, PeriodResponse, ScheduleResponse, TimeResponse, GapResponse
from ..services import crud
from ..services.algorithm import discover_gap_types, generate_schedules, sort_schedules

router = APIRouter()


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _period_to_resp(p) -> PeriodResponse:
    return PeriodResponse(
        db_id=p.db_id,
        period_id=p.period_id,
        times=[
            TimeResponse(
                db_id=t.db_id,
                days=t.days,
                time_start=t.time_start,
                time_end=t.time_end,
                location=t.location,
                instructor=t.instructor,
                class_type=t.class_type,
            )
            for t in p.times
        ],
    )


# ---------------------------------------------------------------------------
# Generate
# ---------------------------------------------------------------------------

@router.post(
    "/generate",
    response_model=GenerateSchedulesResponse,
    summary="Generate all valid schedules and rank them by preference score",
)
def generate(db: sqlite3.Connection = Depends(get_db)):
    """
    Loads all courses and preferences from the database, runs the schedule
    generation algorithm, scores every valid schedule, and returns them sorted
    highest-score-first.

    This is the core action of the whole app — the frontend calls this
    whenever the user wants to see their options.
    """
    courses = crud.load_all_courses(db)
    prefs   = crud.load_preferences(db)

    # Run the algorithm
    schedules = generate_schedules(courses)

    # Discover any new gap types and persist them at score=0
    new_gap_count = discover_gap_types(schedules, prefs)
    if new_gap_count:
        crud.save_preferences(db, prefs)

    # Score and sort
    ranked = sort_schedules(schedules, prefs)

    response_schedules = []
    for rank, s in enumerate(ranked, start=1):
        response_schedules.append(
            ScheduleResponse(
                rank=rank,
                score=s.score,
                periods=[_period_to_resp(p) for p in s.order],
                gaps=[
                    GapResponse(
                        time_start=g.time_start,
                        time_end=g.time_end,
                        time_length=g.time_length,
                        location_start=g.location_start,
                        location_end=g.location_end,
                        score=g.score,
                    )
                    for g in s.gaps
                ],
            )
        )

    return GenerateSchedulesResponse(total=len(ranked), schedules=response_schedules)