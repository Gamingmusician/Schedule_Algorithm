"""
api/main.py
-----------
FastAPI application entry point.

Run with:
    uvicorn app.api.main:app --reload
"""

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .database import get_raw_connection, init_db
from .routers import courses, preferences, schedules


# ---------------------------------------------------------------------------
# Lifespan: runs once on startup / shutdown
# ---------------------------------------------------------------------------
@asynccontextmanager
async def lifespan(app: FastAPI):
    """Initialize the database schema on startup."""
    conn = get_raw_connection()
    conn.execute("PRAGMA foreign_keys = ON;")
    init_db(conn)
    conn.close()
    yield
    # Add any cleanup here (close pools, etc.)


# ---------------------------------------------------------------------------
# App
# ---------------------------------------------------------------------------
app = FastAPI(
    title="Schedule Algorithm API",
    description=(
        "Generate and rank every valid college class schedule "
        "from a set of courses, sections, and user preferences."
    ),
    version="1.0.0",
    lifespan=lifespan,
)

# Allow the frontend (any origin during development) to call this API.
# Tighten allow_origins to your deployed frontend URL in production.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ---------------------------------------------------------------------------
# Routers
# ---------------------------------------------------------------------------
app.include_router(courses.router,     prefix="/courses",     tags=["Courses"])
app.include_router(preferences.router, prefix="/preferences", tags=["Preferences"])
app.include_router(schedules.router,   prefix="/schedules",   tags=["Schedules"])


# ---------------------------------------------------------------------------
# Health check
# ---------------------------------------------------------------------------
@app.get("/", tags=["Health"])
async def root():
    return {"message": "Schedule Algorithm API", "status": "ok"}


@app.get("/health", tags=["Health"])
async def health():
    return {"status": "ok"}