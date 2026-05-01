"""
api/routers/courses.py
----------------------
CRUD endpoints for Courses, Periods, and Times.

Base path: /courses  (registered in main.py)
"""

import sqlite3
from typing import List

from fastapi import APIRouter, Depends, HTTPException, status

from ..database import get_db
from ..models import Course, Period, Time
from ..schemas import (
    CourseCreate, CourseResponse, CourseUpdate,
    PeriodCreate, PeriodResponse, PeriodUpdate,
    TimeCreate, TimeResponse, TimeUpdate,
)
from ..services import crud

router = APIRouter()


# ---------------------------------------------------------------------------
# Helpers: domain model -> Pydantic response
# ---------------------------------------------------------------------------

def _time_to_resp(t: Time) -> TimeResponse:
    return TimeResponse(
        db_id=t.db_id,
        days=t.days,
        time_start=t.time_start,
        time_end=t.time_end,
        location=t.location,
        instructor=t.instructor,
        class_type=t.class_type,
    )


def _period_to_resp(p: Period) -> PeriodResponse:
    return PeriodResponse(
        db_id=p.db_id,
        period_id=p.period_id,
        times=[_time_to_resp(t) for t in p.times],
    )


def _course_to_resp(c: Course) -> CourseResponse:
    return CourseResponse(
        db_id=c.db_id,
        title=c.title,
        course_id=c.course_id,
        periods=[_period_to_resp(p) for p in c.periods],
    )


# ---------------------------------------------------------------------------
# Courses
# ---------------------------------------------------------------------------

@router.get("/", response_model=List[CourseResponse], summary="List all courses")
def list_courses(db: sqlite3.Connection = Depends(get_db)):
    return [_course_to_resp(c) for c in crud.load_all_courses(db)]


@router.post("/", response_model=CourseResponse, status_code=status.HTTP_201_CREATED,
             summary="Create a new course")
def create_course(body: CourseCreate, db: sqlite3.Connection = Depends(get_db)):
    course = Course(title=body.title, course_id=body.course_id)
    crud.save_course(db, course)

    for p_data in body.periods:
        period = Period(period_id=p_data.period_id)
        course.add_period(period)
        crud.save_period(db, course, period)

        for t_data in p_data.times:
            time = Time(**t_data.model_dump())
            period.add_time(time)
            crud.save_time(db, period, time)

    return _course_to_resp(course)


@router.get("/{course_db_id}", response_model=CourseResponse, summary="Get one course")
def get_course(course_db_id: int, db: sqlite3.Connection = Depends(get_db)):
    course = crud.get_course_by_db_id(db, course_db_id)
    if not course:
        raise HTTPException(status_code=404, detail="Course not found")
    return _course_to_resp(course)


@router.patch("/{course_db_id}", response_model=CourseResponse, summary="Update course title or ID")
def update_course(course_db_id: int, body: CourseUpdate, db: sqlite3.Connection = Depends(get_db)):
    course = crud.get_course_by_db_id(db, course_db_id)
    if not course:
        raise HTTPException(status_code=404, detail="Course not found")
    if body.title is not None:
        course.title = body.title
    if body.course_id is not None:
        course.course_id = body.course_id
    crud.save_course(db, course)
    return _course_to_resp(course)


@router.delete("/{course_db_id}", status_code=status.HTTP_204_NO_CONTENT,
               summary="Delete a course and all its periods/times")
def delete_course(course_db_id: int, db: sqlite3.Connection = Depends(get_db)):
    course = crud.get_course_by_db_id(db, course_db_id)
    if not course:
        raise HTTPException(status_code=404, detail="Course not found")
    crud.delete_course(db, course)


# ---------------------------------------------------------------------------
# Periods (nested under a course)
# ---------------------------------------------------------------------------

@router.post("/{course_db_id}/periods", response_model=PeriodResponse,
             status_code=status.HTTP_201_CREATED, summary="Add a period/section to a course")
def add_period(course_db_id: int, body: PeriodCreate, db: sqlite3.Connection = Depends(get_db)):
    course = crud.get_course_by_db_id(db, course_db_id)
    if not course:
        raise HTTPException(status_code=404, detail="Course not found")

    period = Period(period_id=body.period_id)
    course.add_period(period)
    crud.save_period(db, course, period)

    for t_data in body.times:
        time = Time(**t_data.model_dump())
        period.add_time(time)
        crud.save_time(db, period, time)

    return _period_to_resp(period)


@router.patch("/{course_db_id}/periods/{period_db_id}", response_model=PeriodResponse,
              summary="Update a period's ID string")
def update_period(
    course_db_id: int, period_db_id: int,
    body: PeriodUpdate,
    db: sqlite3.Connection = Depends(get_db),
):
    course = crud.get_course_by_db_id(db, course_db_id)
    if not course:
        raise HTTPException(status_code=404, detail="Course not found")
    period = next((p for p in course.periods if p.db_id == period_db_id), None)
    if not period:
        raise HTTPException(status_code=404, detail="Period not found")
    if body.period_id is not None:
        period.period_id = body.period_id
        crud.save_period(db, course, period)
    return _period_to_resp(period)


@router.delete("/{course_db_id}/periods/{period_db_id}", status_code=status.HTTP_204_NO_CONTENT,
               summary="Delete a period/section")
def delete_period(course_db_id: int, period_db_id: int, db: sqlite3.Connection = Depends(get_db)):
    course = crud.get_course_by_db_id(db, course_db_id)
    if not course:
        raise HTTPException(status_code=404, detail="Course not found")
    period = next((p for p in course.periods if p.db_id == period_db_id), None)
    if not period:
        raise HTTPException(status_code=404, detail="Period not found")
    crud.delete_period(db, period)


# ---------------------------------------------------------------------------
# Times (nested under a period)
# ---------------------------------------------------------------------------

@router.post("/{course_db_id}/periods/{period_db_id}/times", response_model=TimeResponse,
             status_code=status.HTTP_201_CREATED, summary="Add a meeting time to a period")
def add_time(
    course_db_id: int, period_db_id: int,
    body: TimeCreate,
    db: sqlite3.Connection = Depends(get_db),
):
    course = crud.get_course_by_db_id(db, course_db_id)
    if not course:
        raise HTTPException(status_code=404, detail="Course not found")
    period = next((p for p in course.periods if p.db_id == period_db_id), None)
    if not period:
        raise HTTPException(status_code=404, detail="Period not found")

    time = Time(**body.model_dump())
    period.add_time(time)
    crud.save_time(db, period, time)
    return _time_to_resp(time)


@router.patch("/{course_db_id}/periods/{period_db_id}/times/{time_db_id}",
              response_model=TimeResponse, summary="Update fields of a meeting time")
def update_time(
    course_db_id: int, period_db_id: int, time_db_id: int,
    body: TimeUpdate,
    db: sqlite3.Connection = Depends(get_db),
):
    course = crud.get_course_by_db_id(db, course_db_id)
    if not course:
        raise HTTPException(status_code=404, detail="Course not found")
    period = next((p for p in course.periods if p.db_id == period_db_id), None)
    if not period:
        raise HTTPException(status_code=404, detail="Period not found")
    time = next((t for t in period.times if t.db_id == time_db_id), None)
    if not time:
        raise HTTPException(status_code=404, detail="Time not found")

    for field, value in body.model_dump(exclude_none=True).items():
        setattr(time, field, value)
    crud.save_time(db, period, time)
    return _time_to_resp(time)


@router.delete("/{course_db_id}/periods/{period_db_id}/times/{time_db_id}",
               status_code=status.HTTP_204_NO_CONTENT, summary="Delete a meeting time")
def delete_time(
    course_db_id: int, period_db_id: int, time_db_id: int,
    db: sqlite3.Connection = Depends(get_db),
):
    course = crud.get_course_by_db_id(db, course_db_id)
    if not course:
        raise HTTPException(status_code=404, detail="Course not found")
    period = next((p for p in course.periods if p.db_id == period_db_id), None)
    if not period:
        raise HTTPException(status_code=404, detail="Period not found")
    time = next((t for t in period.times if t.db_id == time_db_id), None)
    if not time:
        raise HTTPException(status_code=404, detail="Time not found")
    crud.delete_time(db, time)