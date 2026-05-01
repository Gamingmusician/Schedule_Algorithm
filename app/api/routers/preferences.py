"""
api/routers/preferences.py
---------------------------
Endpoints for reading and updating all user preferences.

Base path: /preferences  (registered in main.py)
"""

import sqlite3
import uuid
from typing import List

from fastapi import APIRouter, Depends, HTTPException, status

from ..database import get_db
from ..models import TimeBlock
from ..schemas import (
    ClassTypeScoreUpdate,
    GapScoreUpdate,
    PreferencesResponse,
    ProfessorScoreCreate,
    ProfessorScoreResponse,
    ScoringModeUpdate,
    TimeBlockCreate,
    TimeBlockResponse,
    VALID_SCORING_MODES,
)
from ..services import crud
from ..services.algorithm import get_score_labels

router = APIRouter()


# ---------------------------------------------------------------------------
# Full snapshot
# ---------------------------------------------------------------------------

@router.get("/", response_model=PreferencesResponse, summary="Get all preferences")
def get_preferences(db: sqlite3.Connection = Depends(get_db)):
    prefs = crud.load_preferences(db)

    prof_list: List[ProfessorScoreResponse] = [
        ProfessorScoreResponse(professor=p, score=s)
        for p, s in prefs.professor_scores.items()
    ] + [
        ProfessorScoreResponse(professor=p, score=s, course_id=cid)
        for (p, cid), s in prefs.professor_class_specific.items()
    ]

    gap_list: List[GapScoreUpdate] = [
        GapScoreUpdate(duration=dur, location_start=ls, location_end=le, score=sc)
        for (dur, ls, le), sc in prefs.gap_score_map.items()
    ]

    tb_list: List[TimeBlockResponse] = [
        TimeBlockResponse(
            db_id=tb.db_id,
            block_id=tb.block_id,
            days=tb.days,
            time_start=tb.time_start,
            time_end=tb.time_end,
            penalty=tb.penalty,
            name=tb.name,
        )
        for tb in prefs.time_blocks
    ]

    return PreferencesResponse(
        scoring_mode=prefs.scoring_mode,
        time_blocks=tb_list,
        class_type_scores=prefs.class_type_scores,
        professor_scores=prof_list,
        gap_score_map=gap_list,
    )


# ---------------------------------------------------------------------------
# Scoring mode
# ---------------------------------------------------------------------------

@router.put("/scoring-mode", summary="Change the scoring mode")
def set_scoring_mode(body: ScoringModeUpdate, db: sqlite3.Connection = Depends(get_db)):
    if body.scoring_mode not in VALID_SCORING_MODES:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid mode. Choose from: {sorted(VALID_SCORING_MODES)}",
        )
    prefs = crud.load_preferences(db)
    prefs.scoring_mode = body.scoring_mode
    crud.save_preferences(db, prefs)
    return {"scoring_mode": prefs.scoring_mode}


@router.get("/scoring-labels", summary="Get score labels for the current scoring mode")
def get_labels(db: sqlite3.Connection = Depends(get_db)):
    prefs = crud.load_preferences(db)
    return {"mode": prefs.scoring_mode, "labels": get_score_labels(prefs.scoring_mode)}


# ---------------------------------------------------------------------------
# Time blocks
# ---------------------------------------------------------------------------

@router.get("/time-blocks", response_model=List[TimeBlockResponse],
            summary="List all time blocks")
def list_time_blocks(db: sqlite3.Connection = Depends(get_db)):
    prefs = crud.load_preferences(db)
    return [
        TimeBlockResponse(
            db_id=tb.db_id, block_id=tb.block_id, days=tb.days,
            time_start=tb.time_start, time_end=tb.time_end,
            penalty=tb.penalty, name=tb.name,
        )
        for tb in prefs.time_blocks
    ]


@router.post("/time-blocks", response_model=TimeBlockResponse,
             status_code=status.HTTP_201_CREATED, summary="Add a time block")
def add_time_block(body: TimeBlockCreate, db: sqlite3.Connection = Depends(get_db)):
    prefs = crud.load_preferences(db)
    # Guarantee uniqueness even if frontend sends a duplicate block_id
    block_id = body.block_id or f"block_{uuid.uuid4().hex[:8]}"
    tb = TimeBlock(
        block_id=block_id,
        days=body.days,
        time_start=body.time_start,
        time_end=body.time_end,
        penalty=-abs(body.penalty),   # always store as negative
        name=body.name,
    )
    prefs.time_blocks.append(tb)
    crud.save_preferences(db, prefs)
    # Reload to get the db_id that was assigned
    saved = next(t for t in crud.load_preferences(db).time_blocks if t.block_id == block_id)
    return TimeBlockResponse(
        db_id=saved.db_id, block_id=saved.block_id, days=saved.days,
        time_start=saved.time_start, time_end=saved.time_end,
        penalty=saved.penalty, name=saved.name,
    )


@router.delete("/time-blocks/{block_id}", status_code=status.HTTP_204_NO_CONTENT,
               summary="Delete a time block by its block_id string")
def delete_time_block(block_id: str, db: sqlite3.Connection = Depends(get_db)):
    prefs = crud.load_preferences(db)
    original_len = len(prefs.time_blocks)
    prefs.time_blocks = [tb for tb in prefs.time_blocks if tb.block_id != block_id]
    if len(prefs.time_blocks) == original_len:
        raise HTTPException(status_code=404, detail="Time block not found")
    crud.save_preferences(db, prefs)


# ---------------------------------------------------------------------------
# Class type preferences
# ---------------------------------------------------------------------------

@router.put("/class-types", summary="Set scores for In-Person / Online / Hybrid")
def set_class_type_scores(body: ClassTypeScoreUpdate, db: sqlite3.Connection = Depends(get_db)):
    prefs = crud.load_preferences(db)
    prefs.class_type_scores.update(body.scores)
    crud.save_preferences(db, prefs)
    return {"class_type_scores": prefs.class_type_scores}


# ---------------------------------------------------------------------------
# Professor preferences
# ---------------------------------------------------------------------------

@router.get("/professors", response_model=List[ProfessorScoreResponse],
            summary="List all professor preferences")
def list_professor_prefs(db: sqlite3.Connection = Depends(get_db)):
    prefs = crud.load_preferences(db)
    result = [ProfessorScoreResponse(professor=p, score=s) for p, s in prefs.professor_scores.items()]
    result += [
        ProfessorScoreResponse(professor=p, score=s, course_id=cid)
        for (p, cid), s in prefs.professor_class_specific.items()
    ]
    return result


@router.post("/professors", response_model=ProfessorScoreResponse,
             status_code=status.HTTP_201_CREATED, summary="Set a professor preference")
def set_professor_pref(body: ProfessorScoreCreate, db: sqlite3.Connection = Depends(get_db)):
    prefs = crud.load_preferences(db)
    if body.course_id:
        prefs.professor_class_specific[(body.professor, body.course_id)] = body.score
    else:
        prefs.professor_scores[body.professor] = body.score
    crud.save_preferences(db, prefs)
    return ProfessorScoreResponse(professor=body.professor, score=body.score, course_id=body.course_id)


@router.delete("/professors/{professor}", status_code=status.HTTP_204_NO_CONTENT,
               summary="Remove all preferences for a professor")
def delete_professor_pref(professor: str, db: sqlite3.Connection = Depends(get_db)):
    prefs = crud.load_preferences(db)
    removed = False
    if professor in prefs.professor_scores:
        del prefs.professor_scores[professor]
        removed = True
    keys_to_remove = [k for k in prefs.professor_class_specific if k[0] == professor]
    for k in keys_to_remove:
        del prefs.professor_class_specific[k]
        removed = True
    if not removed:
        raise HTTPException(status_code=404, detail="Professor preference not found")
    crud.save_preferences(db, prefs)


# ---------------------------------------------------------------------------
# Gap preferences
# ---------------------------------------------------------------------------

@router.get("/gaps", response_model=List[GapScoreUpdate], summary="List all gap preferences")
def list_gap_prefs(db: sqlite3.Connection = Depends(get_db)):
    prefs = crud.load_preferences(db)
    return [
        GapScoreUpdate(duration=dur, location_start=ls, location_end=le, score=sc)
        for (dur, ls, le), sc in prefs.gap_score_map.items()
    ]


@router.put("/gaps", response_model=GapScoreUpdate,
            summary="Set or update the score for a specific gap type")
def set_gap_pref(body: GapScoreUpdate, db: sqlite3.Connection = Depends(get_db)):
    prefs = crud.load_preferences(db)
    prefs.gap_score_map[(body.duration, body.location_start, body.location_end)] = body.score
    crud.save_preferences(db, prefs)
    return body


@router.delete("/gaps", status_code=status.HTTP_204_NO_CONTENT,
               summary="Remove a gap preference (pass duration + locations as query params)")
def delete_gap_pref(
    duration: int,
    location_start: str,
    location_end: str,
    db: sqlite3.Connection = Depends(get_db),
):
    prefs = crud.load_preferences(db)
    key = (duration, location_start, location_end)
    if key not in prefs.gap_score_map:
        raise HTTPException(status_code=404, detail="Gap preference not found")
    del prefs.gap_score_map[key]
    crud.save_preferences(db, prefs)