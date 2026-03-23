"""
Schedule Algorithm
By: _____




This program is designed to assist college students in scheduling a class schedule with a ranking.


The user inputs the classes that they'd like to schedule, along with their sections.
The user inputs all of the sections' information, such as time and location.


Once all info is input, the user provides their preference, such as professors and times.


With all of this information, the user can have all schedules generated.
With preferences set, the schedules will be ranked based on how well they fulfill the preferences.
"""

from __future__ import annotations  # Allows forward references in type hints



from typing import List, Sequence, Optional, Tuple, Any, Dict
import re


import sqlite3
import os








# = = = = = Data = = = = =
class Course:
    """
    Stores information for a course.
    Info:
        title
        id
    Data:
        periods (Period)
    """
    def __init__(
        self,
        title: str,
        course_id: str,
        db_id: Optional[int] = None
    ):
        self.title = title
        self.course_id = course_id
        self.periods: List['Period'] = []
        self.db_id = db_id


    def add_period(self, period: 'Period') -> None:
        self.periods.append(period)
        period.parent_course = self  # Set parent reference


    def __repr__(self):
        return f"Course(title={self.title!r}, course_id={self.course_id!r}, periods={len(self.periods)})"




class Period:
    """
    Stores a course's periods and each period's times.
    Info:
        period_id
        parent_course (reference to parent Course)
    Data:
        times (Time)
    """
    def __init__(
        self,
        period_id: str,
        db_id: Optional[int] = None
    ):
        self.period_id = period_id
        self.db_id = db_id
        self.times: List[Time] = []
        self.parent_course: Optional[Course] = None  # Set when added to course


    def add_time(self, time: Time) -> None:
        self.times.append(time)


    def __repr__(self) -> str:
        return f"Period(id={self.period_id!r}, times={len(self.times)})"




class Time:
    """
    Stores a period's time and respective information.
    Info:
        days
        time
            start
            end
        location
        instructor
    """
    def __init__(
        self,
        days: Sequence[str],
        time_start: str,
        time_end: str,
        location: str = "",
        instructor: str = "",
        class_type: str = "",
        db_id: Optional[int] = None
    ):
        self.days: List[str] = list(days)
        self.time_start = time_start
        self.time_end = time_end
        self.location = location
        self.instructor = instructor
        self.class_type = class_type
        self.db_id = db_id


    def __repr__(self) -> str:
        #days_str = ','.join(self.days)
        #return f"Time(days=[{days_str}], {self.time_start}-{self.time_end}, loc={self.location!r})"
        type_str = f", type={self.class_type!r}" if self.class_type else ""
        return f"Time(...{type_str})"




class Gap:
    """
    Stores gap information between two times in a schedule.
    Info:
        time
            start
            end
            length
        location
            start
            end
        score (user-assigned score for this gap)
    """
    def __init__(
        self,
        time_start: str,
        time_end: str,
        time_length: int,
        location_start: str,
        location_end: str,
        score: int = 0,
        db_id: Optional[int] = None
    ):
        self.time_start = time_start
        self.time_end = time_end
        self.time_length = time_length
        self.location_start = location_start
        self.location_end = location_end
        self.score = score
        self.db_id = db_id


    def get_signature(self) -> Tuple[int, str, str]:
        """
        Get unique signature for this gap type.
        Used to identify duplicate gap types across schedules.
        """
        return (self.time_length, self.location_start, self.location_end)
   
    def __repr__(self) -> str:
        return f"Gap({self.time_start}-{self.time_end}, {self.time_length}min, score={self.score})"




class Schedule:
    """
    Stores all periods to make up a valid and completed schedule.
    Info:
        score
    Data:
        order (Period)
        gaps (Gap)
    """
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




class UserPreferences:
    """
    Stores all user preference settings for schedule scoring.
    """
    def __init__(self):
        # Time blocks to avoid
        self.time_blocks: List[TimeBlock] = []


        # Class type preferences
        # Format: class_type -> score
        self.class_type_scores: Dict[str, int] = {}


        # Professor preferences
        # Default: all courses
        self.professor_scores: Dict[str, int] = {}


        # Professor class-specific overrides
        # Format: (professor, course_id) -> score
        self.professor_class_specific: Dict[Tuple[str, str], int] = {}


        # Gap preferences
        # Format: signiature -> score
        self.gap_score_map: Dict[Tuple[int, str, str], int] = {}


        # Scoring system configuration
        self.scoring_mode: str = "basic_exponential"
   
    def get_professor_score(self, professor: str, course_id: str) -> int:
        """Check class-specific first, then default"""
        key = (professor, course_id)
        if key in self.professor_class_specific:
            return self.professor_class_specific[key]
        return self.professor_scores.get(professor, 0)
   
    def get_gap_score(self, gap: Gap) -> int:
        """Get score based on gap signature"""
        sig = gap.get_signature()
        return self.gap_score_map.get(sig, 0)




class TimeBlock:
    """
    User-defined time periods to avoid.
    When a schedule has classes during these times, penalty is applied.
    """
    def __init__(
        self,
        block_id: str,
        days: List[str],
        time_start: str,
        time_end: str,
        penalty: int,
        name: str = "",
        db_id: Optional[int] = None
    ):
        self.block_id = block_id
        self.days = days
        self.time_start = time_start
        self.time_end = time_end
        self.penalty = penalty
        self.name = name if name else self._auto_generate_name()
        self.db_id = db_id
   
    def _auto_generate_name(self) -> str:
        """
        Generate name from days and times if no name is provided
        """
        days_str = ",".join(self.days) if self.days else "Any day"
        return f"{days_str} {self.time_start}-{self.time_end}"






# Global list of courses
courses: List[Course] = []




# Global user preferences
user_preferences: UserPreferences = UserPreferences()






# DB
DB_FILE = os.path.join(os.path.dirname(__file__), "schedule.db")




def _serialize_days(days: List[str]) -> str:
    return ",".join(days)


def _deserialize_days(raw: str) -> List[str]:
    if not raw:
        return []
    return [p for p in raw.split(",") if p]








# ===== Helper Functions =====
def clear_screen():
    """
    Clear the terminal Screen.
    """
    os.system('cls' if os.name == 'nt' else 'clear')


def _parse_days(raw: str) -> List[str]:
    """
    Turn user input like 'Mon,Wed' or 'Tue Thu' into ['Mon','Wed'].
    """
    if not raw:
        return []
    parts = re.split(r"[,\s]+", raw.strip())
    return [p.strip().capitalize() for p in parts if p.strip()]


def _valid_time_format(t: str) -> bool:
    """
    Accept H:MM or HH:MM with 0<=H<=23 and 0<=MM<=59.
    """
    if not t:
        return False
    m = re.fullmatch(r"(\d{1,2}):(\d{2})", t.strip())
    if not m:
        return False
    h, mm = int(m.group(1)), int(m.group(2))
    return 0 <= h <= 23 and 0 <= mm <= 59


def time_to_minutes(time_str: str) -> int:
    """
    Convert time string (HH:MM) to minutes since midnight.
    Returns 0 for empty/invalid strings.
    """
    if not time_str or not _valid_time_format(time_str):
        return 0
    h, m = map(int, time_str.split(":"))
    return h * 60 + m


def minutes_to_time(minutes: int) -> str:
    """
    Convert minutes since midnight to time string (HH:MM).
    """
    h = minutes // 60
    m = minutes % 60
    return f"{h:02d}:{m:02d}"


def minutes_to_duration(minutes: int) -> str:
    """
    Converts minutes to duration string (h:mm format).
    Examples: 45 -> "0:45", 90 -> "1:30, 150 -> "2:30"
    """
    h = minutes // 60
    m = minutes % 60
    return f"{h}:{m:02d}"


def times_conflict(time1: Time, time2: Time) -> bool:
    """
    Check if two Time objects conflict.
    Returns True if they overlap on any day and have overlapping times.
    """
    # If either has no days or no times, they can't conflict
    if not time1.days or not time2.days:
        return False
    if not time1.time_start or not time1.time_end:
        return False
    if not time2.time_start or not time2.time_end:
        return False




    # Check if they share any days
    shared_days = set(time1.days) & set(time2.days)
    if not shared_days:
        return False




    # They share at least one day, now check time overlap
    t1_start = time_to_minutes(time1.time_start)
    t1_end = time_to_minutes(time1.time_end)
    t2_start = time_to_minutes(time2.time_start)
    t2_end = time_to_minutes(time2.time_end)




    # Check if time ranges overlap
    # Two ranges [a,b] and [c,d] overlap if: a < d AND c < b
    return t1_start < t2_end and t2_start < t1_end


def periods_conflict(period1: Period, period2: Period) -> bool:
    """
    Check if two periods have a scheduling conflict.
    Returns True if ANY time from period1 conflicts with ANY time from period2.
    """
    # Check all combinations of times
    for time1 in period1.times:
        for time2 in period2.times:
            if times_conflict(time1, time2):
                return True
    return False


def is_valid_schedule(periods: List[Period]) -> bool:
    """
    Check if a list of periods forms a valid schedule (no conflicts).
    Returns True if no two periods conflict.
    """
    for i in range(len(periods)):
        for j in range(i + 1, len(periods)):
            if periods_conflict(periods[i], periods[j]):
                return False
    return True


def calculate_gaps_for_schedule(schedule: Schedule) -> None:
    """
    Calculate gaps between consecutive classes in a schedule.
    Populates schedule.gaps with Gap objects.
   
    For each day, finds all Time objects, sorts them chronologically,
    and creates Gap objects for time between consecutive classes.
    """
    schedule.gaps = []  # Clear existing gaps
   
    # Collect all times from all periods, organized by day
    times_by_day: dict[str, List[Tuple[Time, Period]]] = {}
   
    for period in schedule.order:
        for time in period.times:
            for day in time.days:
                if day not in times_by_day:
                    times_by_day[day] = []
                times_by_day[day].append((time, period))
   
    # For each day, sort times and find gaps
    for day, time_period_list in times_by_day.items():
        # Sort by start time
        time_period_list.sort(key=lambda tp: time_to_minutes(tp[0].time_start))
       
        # Find gaps between consecutive times
        for i in range(len(time_period_list) - 1):
            current_time, current_period = time_period_list[i]
            next_time, next_period = time_period_list[i + 1]
           
            current_end = time_to_minutes(current_time.time_end)
            next_start = time_to_minutes(next_time.time_start)
           
            # Only create gap if there's actual time between classes
            if next_start > current_end:
                gap_length = next_start - current_end
                gap_start_str = current_time.time_end
                gap_end_str = next_time.time_start
               
                gap = Gap(
                    time_start=gap_start_str,
                    time_end=gap_end_str,
                    time_length=gap_length,
                    location_start=current_time.location,
                    location_end=next_time.location,
                    score=0  # Default score, will be set by user preferences
                )
                schedule.add_gap(gap)


def open_db(path: str = DB_FILE) -> sqlite3.Connection:
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    return conn


def init_db(conn: sqlite3.Connection) -> None:
    """Create tables if they don't exist."""
    cur = conn.cursor()
   
    # Existing tables
    cur.execute("""
    CREATE TABLE IF NOT EXISTS courses (
        id INTEGER PRIMARY KEY,
        title TEXT NOT NULL,
        course_code TEXT NOT NULL
    );
    """)
    cur.execute("""
    CREATE TABLE IF NOT EXISTS periods (
        id INTEGER PRIMARY KEY,
        course_id INTEGER NOT NULL,
        period_code TEXT NOT NULL,
        FOREIGN KEY(course_id) REFERENCES courses(id) ON DELETE CASCADE
    );
    """)
    cur.execute("""
    CREATE TABLE IF NOT EXISTS times (
        id INTEGER PRIMARY KEY,
        period_id INTEGER NOT NULL,
        days TEXT,
        time_start TEXT,
        time_end TEXT,
        location TEXT,
        instructor TEXT,
        class_type TEXT DEFAULT '',
        FOREIGN KEY(period_id) REFERENCES periods(id) ON DELETE CASCADE
    );
    """)
   
    # NEW: Preference tables
    cur.execute("""
    CREATE TABLE IF NOT EXISTS time_blocks (
        id INTEGER PRIMARY KEY,
        block_id TEXT NOT NULL,
        days TEXT NOT NULL,
        time_start TEXT NOT NULL,
        time_end TEXT NOT NULL,
        penalty INTEGER NOT NULL,
        name TEXT
    );
    """)
   
    cur.execute("""
    CREATE TABLE IF NOT EXISTS class_type_preferences (
        id INTEGER PRIMARY KEY,
        type_name TEXT UNIQUE NOT NULL,
        score INTEGER NOT NULL
    );
    """)
   
    cur.execute("""
    CREATE TABLE IF NOT EXISTS professor_preferences (
        id INTEGER PRIMARY KEY,
        professor_name TEXT UNIQUE NOT NULL,
        score INTEGER NOT NULL
    );
    """)
   
    cur.execute("""
    CREATE TABLE IF NOT EXISTS professor_class_preferences (
        id INTEGER PRIMARY KEY,
        professor_name TEXT NOT NULL,
        course_id TEXT NOT NULL,
        score INTEGER NOT NULL,
        UNIQUE(professor_name, course_id)
    );
    """)
   
    cur.execute("""
    CREATE TABLE IF NOT EXISTS gap_preferences (
        id INTEGER PRIMARY KEY,
        duration INTEGER NOT NULL,
        location_start TEXT NOT NULL,
        location_end TEXT NOT NULL,
        score INTEGER NOT NULL,
        UNIQUE(duration, location_start, location_end)
    );
    """)
   
    cur.execute("""
    CREATE TABLE IF NOT EXISTS preference_settings (
        id INTEGER PRIMARY KEY,
        scoring_mode TEXT NOT NULL DEFAULT 'basic_exponential'
    );
    """)
   
    # Check if class_type column exists in times table, add if not (for existing databases)
    cur.execute("PRAGMA table_info(times)")
    columns = [col[1] for col in cur.fetchall()]
    if 'class_type' not in columns:
        cur.execute("ALTER TABLE times ADD COLUMN class_type TEXT DEFAULT ''")
   
    conn.commit()




# module-level connection (will be created in __main__)
DB_CONN: Optional[sqlite3.Connection] = None








# ===== Phase 2: Scoring System =====


def convert_word_to_score(word: str, mode: str) -> Optional[int]:
    """
    Convert a preference word to a numerical score.
   
    Args:
        word: User's preference (e.g., "Like", "Dislike")
        mode: Scoring mode ("basic_linear" or "basic_exponential")
   
    Returns:
        Integer score based on the mode, or None if invalid word
    """
    word_lower = word.lower().strip()
   
    # Basic linear mapping (-4 to +4, even spacing)
    linear_map = {
        "absolute dislike": -4,
        "absolutely dislike": -4,
        "strongly dislike": -3,
        "dislike": -2,
        "slightly dislike": -1,
        "neutral": 0,
        "no preference": 0,
        "slightly like": 1,
        "like": 2,
        "strongly like": 3,
        "absolute like": 4,
        "absolutely like": 4
    }
   
    # Basic exponential mapping (stronger extremes)
    exponential_map = {
        "absolute dislike": -10,
        "absolutely dislike": -10,
        "strongly dislike": -4,
        "dislike": -2,
        "slightly dislike": -1,
        "neutral": 0,
        "no preference": 0,
        "slightly like": 1,
        "like": 2,
        "strongly like": 4,
        "absolute like": 10,
        "absolutely like": 10
    }
   
    if mode == "basic_linear":
        return linear_map.get(word_lower)
    elif mode == "basic_exponential":
        return exponential_map.get(word_lower)
    else:
        # For scale modes, word conversion doesn't apply
        return None




def get_score_labels(mode: str) -> List[Tuple[str, int]]:
    """
    Get list of (label, score) tuples for display.
   
    Args:
        mode: Scoring mode
   
    Returns:
        List of tuples showing label and corresponding score
    """
    if mode == "basic_linear":
        return [
            ("Absolute Dislike", -4),
            ("Strongly Dislike", -3),
            ("Dislike", -2),
            ("Slightly Dislike", -1),
            ("Neutral", 0),
            ("Slightly Like", 1),
            ("Like", 2),
            ("Strongly Like", 3),
            ("Absolute Like", 4)
        ]
    elif mode == "basic_exponential":
        return [
            ("Absolute Dislike", -10),
            ("Strongly Dislike", -4),
            ("Dislike", -2),
            ("Slightly Dislike", -1),
            ("Neutral", 0),
            ("Slightly Like", 1),
            ("Like", 2),
            ("Strongly Like", 4),
            ("Absolute Like", 10)
        ]
    elif mode == "scale_1_5":
        return [(str(i), i) for i in range(1, 6)]
    elif mode == "scale_0_10":
        return [(str(i), i) for i in range(0, 11)]
    elif mode == "scale_neg10_10":
        return [(str(i), i) for i in range(-10, 11)]
    else:
        # Default to basic_exponential
        return get_score_labels("basic_exponential")




def validate_score_input(input_str: str, mode: str) -> Tuple[bool, Optional[int]]:
    """
    Validate user's score input and convert to integer.
   
    Args:
        input_str: User's input (word, number 1-9 for selection, or direct score)
        mode: Scoring mode
   
    Returns:
        Tuple of (is_valid, score_value)
    """
    input_clean = input_str.strip()
   
    # Check if it's a cancel command
    if input_clean.lower() == 'c':
        return (True, None)
   
    # Try word conversion first (for basic modes)
    if mode in ["basic_linear", "basic_exponential"]:
        word_score = convert_word_to_score(input_clean, mode)
        if word_score is not None:
            return (True, word_score)
   
    # Try parsing as integer
    try:
        num = int(input_clean)
       
        # Check if it's a numbered selection (1-9)
        if 1 <= num <= 9:
            # Convert selection number to score
            labels = get_score_labels(mode)
            # Reverse list so 1=most positive, 9=most negative
            reversed_labels = list(reversed(labels))
            if num - 1 < len(reversed_labels):
                # Return the score for this selection
                return (True, reversed_labels[num - 1][1])
       
        # Otherwise, try treating it as a direct score value
        score = num
       
        # Validate range based on mode
        if mode == "basic_linear":
            if -4 <= score <= 4:
                return (True, score)
        elif mode == "basic_exponential":
            if score in [-10, -4, -2, -1, 0, 1, 2, 4, 10]:
                return (True, score)
        elif mode == "scale_1_5":
            if 1 <= score <= 5:
                return (True, score)
        elif mode == "scale_0_10":
            if 0 <= score <= 10:
                return (True, score)
        elif mode == "scale_neg10_10":
            if -10 <= score <= 10:
                return (True, score)
       
        # If we get here, number was out of valid range
        return (False, None)
   
    except ValueError:
        # Not a valid number
        return (False, None)




def prompt_for_score(item_description: str, mode: Optional[str] = None) -> Optional[int]:
    """
    Interactive prompt to get a score from the user.
   
    Args:
        item_description: What's being scored (e.g., "Dr. Smith")
        mode: Scoring mode (defaults to user_preferences.scoring_mode)
   
    Returns:
        Integer score, or None if cancelled
    """
    if mode is None:
        mode = user_preferences.scoring_mode
   
    print(f"\nSetting preference for: {item_description}")
    print("\nEnter your preference:")
   
    # Display options as numbered list (most positive first)
    labels = get_score_labels(mode)
    reversed_labels = list(reversed(labels))  # Reverse so 1=most positive
   
    for idx, (label, score) in enumerate(reversed_labels, start=1):
        print(f"    {idx}. {label}")
   
    print()
   
    # Get input
    while True:
        user_input = input("Enter number or word (or 'c' to cancel): ").strip()
       
        is_valid, score = validate_score_input(user_input, mode)
       
        if is_valid:
            if score is None:
                # User cancelled
                print("Cancelled.")
                return None
            # Valid score - echo back what user entered
            print(f"Preference set for {item_description}: {user_input}")
            return score
        else:
            print(f"Invalid input. Please enter 1-{len(labels)}, a preference word, or 'c' to cancel.")




def save_scoring_mode(conn: sqlite3.Connection, mode: str) -> None:
    """
    Save the scoring mode to database.
   
    Args:
        conn: Database connection
        mode: Scoring mode to save
    """
    cur = conn.cursor()
   
    # Clear existing setting
    cur.execute("DELETE FROM preference_settings")
   
    # Insert new setting
    cur.execute("INSERT INTO preference_settings (scoring_mode) VALUES (?)", (mode,))
    conn.commit()




def load_preferences_from_db(conn: sqlite3.Connection) -> None:
    """
    Load user preferences from database.
    Populates the global user_preferences object.
   
    Args:
        conn: Database connection
    """
    global user_preferences
    cur = conn.cursor()
   
    # Load scoring mode
    cur.execute("SELECT scoring_mode FROM preference_settings LIMIT 1")
    row = cur.fetchone()
    if row:
        user_preferences.scoring_mode = row["scoring_mode"]
   
    # TODO: Load other preferences (time blocks, professors, etc.) in Phase 3


# ===== Phase 3-6: Complete Preference System =====

# === Phase 6: Database Persistence Functions ===

def save_time_blocks_to_db(conn: sqlite3.Connection) -> None:
    """Save all time blocks to database."""
    cur = conn.cursor()
    
    # Clear existing time blocks
    cur.execute("DELETE FROM time_blocks")
    
    # Insert all time blocks
    for tb in user_preferences.time_blocks:
        days_str = ",".join(tb.days)
        cur.execute("""
            INSERT INTO time_blocks (block_id, days, time_start, time_end, penalty, name)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (tb.block_id, days_str, tb.time_start, tb.time_end, tb.penalty, tb.name))
        tb.db_id = cur.lastrowid
    
    conn.commit()


def load_time_blocks_from_db(conn: sqlite3.Connection) -> None:
    """Load all time blocks from database."""
    global user_preferences
    cur = conn.cursor()
    
    cur.execute("SELECT * FROM time_blocks ORDER BY id")
    rows = cur.fetchall()
    
    user_preferences.time_blocks = []
    for row in rows:
        days = row["days"].split(",") if row["days"] else []
        tb = TimeBlock(
            block_id=row["block_id"],
            days=days,
            time_start=row["time_start"],
            time_end=row["time_end"],
            penalty=row["penalty"],
            name=row["name"] or "",
            db_id=row["id"]
        )
        user_preferences.time_blocks.append(tb)


def save_all_preferences_to_db(conn: sqlite3.Connection) -> None:
    """Save all preferences to database."""
    cur = conn.cursor()
    
    # Save time blocks
    save_time_blocks_to_db(conn)
    
    # Save class type preferences
    cur.execute("DELETE FROM class_type_preferences")
    for class_type, score in user_preferences.class_type_scores.items():
        cur.execute("""
            INSERT INTO class_type_preferences (type_name, score)
            VALUES (?, ?)
        """, (class_type, score))
    
    # Save professor preferences (default)
    cur.execute("DELETE FROM professor_preferences")
    for professor, score in user_preferences.professor_scores.items():
        cur.execute("""
            INSERT INTO professor_preferences (professor_name, score)
            VALUES (?, ?)
        """, (professor, score))
    
    # Save professor class-specific preferences
    cur.execute("DELETE FROM professor_class_preferences")
    for (professor, course_id), score in user_preferences.professor_class_specific.items():
        cur.execute("""
            INSERT INTO professor_class_preferences (professor_name, course_id, score)
            VALUES (?, ?, ?)
        """, (professor, course_id, score))
    
    # Save gap preferences
    cur.execute("DELETE FROM gap_preferences")
    for (time_length, location_start, location_end), score in user_preferences.gap_score_map.items():
        cur.execute("""
            INSERT INTO gap_preferences (duration, location_start, location_end, score)
            VALUES (?, ?, ?, ?)
        """, (time_length, location_start, location_end, score))
    
    conn.commit()


def load_all_preferences_from_db(conn: sqlite3.Connection) -> None:
    """Load all preferences from database."""
    global user_preferences
    cur = conn.cursor()
    
    # Load scoring mode
    cur.execute("SELECT scoring_mode FROM preference_settings LIMIT 1")
    row = cur.fetchone()
    if row:
        user_preferences.scoring_mode = row["scoring_mode"]
    
    # Load time blocks
    load_time_blocks_from_db(conn)
    
    # Load class type preferences
    cur.execute("SELECT type_name, score FROM class_type_preferences")
    user_preferences.class_type_scores = {}
    for row in cur.fetchall():
        user_preferences.class_type_scores[row["type_name"]] = row["score"]
    
    # Load professor preferences (default)
    cur.execute("SELECT professor_name, score FROM professor_preferences")
    user_preferences.professor_scores = {}
    for row in cur.fetchall():
        user_preferences.professor_scores[row["professor_name"]] = row["score"]
    
    # Load professor class-specific preferences
    cur.execute("SELECT professor_name, course_id, score FROM professor_class_preferences")
    user_preferences.professor_class_specific = {}
    for row in cur.fetchall():
        key = (row["professor_name"], row["course_id"])
        user_preferences.professor_class_specific[key] = row["score"]
    
    # Load gap preferences
    cur.execute("SELECT duration, location_start, location_end, score FROM gap_preferences")
    user_preferences.gap_score_map = {}
    for row in cur.fetchall():
        key = (row["duration"], row["location_start"], row["location_end"])
        user_preferences.gap_score_map[key] = row["score"]


# === Phase 4: Scoring Algorithm ===

def calculate_schedule_score(schedule: Schedule) -> int:
    """
    Calculate total score for a schedule based on all user preferences.
    
    Args:
        schedule: Schedule to score
    
    Returns:
        Integer score (higher is better)
    """
    total_score = 0
    
    # 1. Check time block violations (penalties)
    for period in schedule.order:
        for time in period.times:
            for block in user_preferences.time_blocks:
                if times_overlap_with_block(time, block):
                    total_score += block.penalty  # Penalty is negative
    
    # 2. Apply class type preferences
    for period in schedule.order:
        for time in period.times:
            if time.class_type in user_preferences.class_type_scores:
                total_score += user_preferences.class_type_scores[time.class_type]
    
    # 3. Apply professor preferences
    for period in schedule.order:
        for time in period.times:
            if time.instructor:
                # Get course_id from period's parent course
                course_id = period.parent_course.course_id if period.parent_course else ""
                prof_score = user_preferences.get_professor_score(time.instructor, course_id)
                total_score += prof_score
    
    # 4. Apply gap preferences
    for gap in schedule.gaps:
        gap_score = user_preferences.get_gap_score(gap)
        total_score += gap_score
    
    return total_score


def times_overlap_with_block(time: Time, block: TimeBlock) -> bool:
    """
    Check if a time overlaps with a time block.
    
    Args:
        time: Time object from a course section
        block: TimeBlock to check against
    
    Returns:
        True if there's overlap, False otherwise
    """
    # Check if days overlap
    if block.days:  # If block has specific days
        if not any(day in block.days for day in time.days):
            return False  # No day overlap
    # If block.days is empty, it applies to all days
    
    # Check if times overlap
    time_start_min = time_to_minutes(time.time_start)
    time_end_min = time_to_minutes(time.time_end)
    block_start_min = time_to_minutes(block.time_start)
    block_end_min = time_to_minutes(block.time_end)
    
    # Times overlap if one starts before the other ends
    return not (time_end_min <= block_start_min or time_start_min >= block_end_min)


def sort_schedules(schedules: List[Schedule]) -> List[Schedule]:
    """
    Sort schedules by score (highest first).
    Calculates and stores scores on each schedule.
    
    Args:
        schedules: List of schedules to sort
    
    Returns:
        Sorted list of schedules (highest score first)
    """
    # Calculate score for each schedule
    for schedule in schedules:
        schedule.score = calculate_schedule_score(schedule)
    
    # Sort by score descending
    return sorted(schedules, key=lambda s: s.score, reverse=True)


# === Phase 3: Preference UI Functions ===

def edit_preferences_menu() -> None:
    """Main menu for editing user preferences."""
    while True:
        print("\n\n===== Edit Preferences =====")
        print("What would you like to edit?")
        print(" 1. Time Blocks (periods to avoid)")
        print(" 2. Class Type Preferences (In-Person/Online/Hybrid)")
        print(" 3. Professor Preferences")
        print(" 4. Gap Preferences")
        print(" 5. Change Scoring Mode")
        print(" 0. Back to Main Menu")
        
        choice = input("Enter your selection: ").strip()
        
        if choice == "1":
            manage_time_blocks()
        elif choice == "2":
            manage_class_type_preferences()
        elif choice == "3":
            manage_professor_preferences()
        elif choice == "4":
            manage_gap_preferences()
        elif choice == "5":
            change_scoring_mode()
        elif choice == "0":
            # Save all preferences before exiting
            save_all_preferences_to_db(DB_CONN)
            return
        else:
            print("Invalid selection. Please try again.")


def manage_time_blocks() -> None:
    """Manage time blocks (periods to avoid)."""
    while True:
        print("\n===== Time Blocks =====")
        
        if not user_preferences.time_blocks:
            print("No time blocks defined.")
        else:
            for idx, tb in enumerate(user_preferences.time_blocks, start=1):
                days_str = ",".join(tb.days) if tb.days else "All days"
                print(f"{idx}. {tb.name} - {days_str} {tb.time_start}-{tb.time_end} (penalty: {tb.penalty})")
        
        print("\nOptions:")
        print(" 1. Add time block")
        print(" 2. Delete time block")
        print(" 0. Back")
        
        choice = input("Enter your selection: ").strip()
        
        if choice == "1":
            add_time_block()
        elif choice == "2":
            delete_time_block()
        elif choice == "0":
            return
        else:
            print("Invalid selection.")


def add_time_block() -> None:
    """Add a new time block."""
    print("\n--- Add Time Block ---")
    
    # Get name
    name = input("Name (optional, press Enter to auto-generate): ").strip()
    
    # Get days
    print("\nDays (leave blank for all days):")
    print("Enter as comma-separated (e.g., M,W,F)")
    days_input = input("Days: ").strip()
    days = [d.strip() for d in days_input.split(",")] if days_input else []
    
    # Get time range
    print("\nTime range:")
    time_start = input("Start time (e.g., 12:00): ").strip()
    time_end = input("End time (e.g., 13:00): ").strip()
    
    # Get penalty using prompt_for_score
    print("\nHow much do you want to avoid this time?")
    penalty = prompt_for_score("this time block")
    
    if penalty is None:
        print("Cancelled.")
        return
    
    # Make penalty negative (it's a penalty)
    penalty = -abs(penalty)
    
    # Generate block ID
    block_id = f"block_{len(user_preferences.time_blocks) + 1}"
    
    # Create time block
    tb = TimeBlock(
        block_id=block_id,
        days=days,
        time_start=time_start,
        time_end=time_end,
        penalty=penalty,
        name=name
    )
    
    user_preferences.time_blocks.append(tb)
    save_time_blocks_to_db(DB_CONN)
    
    print(f"✓ Added time block: {tb.name}")


def delete_time_block() -> None:
    """Delete a time block."""
    if not user_preferences.time_blocks:
        print("No time blocks to delete.")
        return
    
    print("\nSelect time block to delete:")
    for idx, tb in enumerate(user_preferences.time_blocks, start=1):
        print(f"{idx}. {tb.name}")
    
    choice = input("Enter number (or 'c' to cancel): ").strip()
    
    if choice.lower() == 'c':
        return
    
    try:
        idx = int(choice) - 1
        if 0 <= idx < len(user_preferences.time_blocks):
            tb = user_preferences.time_blocks.pop(idx)
            save_time_blocks_to_db(DB_CONN)
            print(f"✓ Deleted: {tb.name}")
        else:
            print("Invalid number.")
    except ValueError:
        print("Invalid input.")


def manage_class_type_preferences() -> None:
    """Manage class type preferences."""
    while True:
        print("\n===== Class Type Preferences =====")
        
        class_types = ["In-Person", "Online", "Hybrid"]
        
        # Show current preferences
        for ct in class_types:
            score = user_preferences.class_type_scores.get(ct, 0)
            print(f"{ct}: {score}")
        
        print("\nOptions:")
        print(" 1. Set In-Person preference")
        print(" 2. Set Online preference")
        print(" 3. Set Hybrid preference")
        print(" 0. Back")
        
        choice = input("Enter your selection: ").strip()
        
        if choice in ["1", "2", "3"]:
            ct_map = {"1": "In-Person", "2": "Online", "3": "Hybrid"}
            class_type = ct_map[choice]
            
            score = prompt_for_score(f"{class_type} classes")
            if score is not None:
                user_preferences.class_type_scores[class_type] = score
                save_all_preferences_to_db(DB_CONN)
        elif choice == "0":
            return
        else:
            print("Invalid selection.")


def manage_professor_preferences() -> None:
    """Manage professor preferences."""
    while True:
        print("\n===== Professor Preferences =====")
        
        print("\nOptions:")
        print(" 1. Set default professor preference")
        print(" 2. Set class-specific professor preference")
        print(" 3. View all professor preferences")
        print(" 4. Delete professor preference")
        print(" 0. Back")
        
        choice = input("Enter your selection: ").strip()
        
        if choice == "1":
            set_default_professor_preference()
        elif choice == "2":
            set_class_specific_professor_preference()
        elif choice == "3":
            view_professor_preferences()
        elif choice == "4":
            delete_professor_preference()
        elif choice == "0":
            return
        else:
            print("Invalid selection.")


def get_all_professors() -> List[str]:
    """
    Extract all unique professor names from all courses.
    
    Returns:
        Sorted list of unique professor names (excludes empty strings)
    """
    professors = set()
    for course in courses:
        for period in course.periods:
            for time in period.times:
                if time.instructor:
                    professors.add(time.instructor)
    return sorted(list(professors))


def select_professor_from_list() -> Optional[str]:
    """
    Show numbered list of all professors and allow selection by number or name.
    
    Returns:
        Professor name if selected, None if cancelled
    """
    all_profs = get_all_professors()
    
    if not all_profs:
        print("No professors found in courses. Add courses with professors first.")
        return None
    
    print("\nSelect professor:")
    for idx, prof in enumerate(all_profs, start=1):
        print(f"    {idx}. {prof}")
    
    print("\nOr type a professor name not in the list.")
    choice = input("Enter number or name (or 'c' to cancel): ").strip()
    
    if choice.lower() == 'c':
        return None
    
    # Try as number first
    try:
        idx = int(choice) - 1
        if 0 <= idx < len(all_profs):
            return all_profs[idx]
    except ValueError:
        pass
    
    # Treat as name
    if choice:
        return choice
    
    return None


def set_default_professor_preference() -> None:
    """Set default preference for a professor (applies to all courses)."""
    professor = select_professor_from_list()
    if not professor:
        print("Cancelled.")
        return
    
    score = prompt_for_score(f"Professor {professor} (default)")
    if score is not None:
        user_preferences.professor_scores[professor] = score
        save_all_preferences_to_db(DB_CONN)


def set_class_specific_professor_preference() -> None:
    """Set preference for a professor in a specific course."""
    professor = select_professor_from_list()
    if not professor:
        print("Cancelled.")
        return
    
    # Show available courses
    if not courses:
        print("No courses available. Add courses first.")
        return
    
    print("\nSelect course:")
    for idx, course in enumerate(courses, start=1):
        print(f"{idx}. {course.title} ({course.course_id})")
    
    choice = input("Enter course number: ").strip()
    try:
        idx = int(choice) - 1
        if 0 <= idx < len(courses):
            course = courses[idx]
            
            score = prompt_for_score(f"Professor {professor} for {course.course_id}")
            if score is not None:
                key = (professor, course.course_id)
                user_preferences.professor_class_specific[key] = score
                save_all_preferences_to_db(DB_CONN)
        else:
            print("Invalid course number.")
    except ValueError:
        print("Invalid input.")



def view_professor_preferences() -> None:
    """View all professor preferences."""
    print("\n--- Professor Preferences ---")
    
    if not user_preferences.professor_scores and not user_preferences.professor_class_specific:
        print("No professor preferences set.")
        return
    
    if user_preferences.professor_scores:
        print("\nDefault preferences:")
        for prof, score in user_preferences.professor_scores.items():
            print(f"  {prof}: {score}")
    
    if user_preferences.professor_class_specific:
        print("\nClass-specific preferences:")
        for (prof, course_id), score in user_preferences.professor_class_specific.items():
            print(f"  {prof} in {course_id}: {score}")
    
    input("\nPress Enter to continue...")


def delete_professor_preference() -> None:
    """Delete a professor preference."""
    all_prefs = []
    
    # Collect all preferences
    for prof, score in user_preferences.professor_scores.items():
        all_prefs.append(("default", prof, "", score))
    
    for (prof, course_id), score in user_preferences.professor_class_specific.items():
        all_prefs.append(("specific", prof, course_id, score))
    
    if not all_prefs:
        print("No professor preferences to delete.")
        return
    
    print("\nSelect preference to delete:")
    for idx, (ptype, prof, course_id, score) in enumerate(all_prefs, start=1):
        if ptype == "default":
            print(f"{idx}. {prof} (default): {score}")
        else:
            print(f"{idx}. {prof} in {course_id}: {score}")
    
    choice = input("Enter number (or 'c' to cancel): ").strip()
    
    if choice.lower() == 'c':
        return
    
    try:
        idx = int(choice) - 1
        if 0 <= idx < len(all_prefs):
            ptype, prof, course_id, score = all_prefs[idx]
            
            if ptype == "default":
                del user_preferences.professor_scores[prof]
                print(f"✓ Deleted default preference for {prof}")
            else:
                key = (prof, course_id)
                del user_preferences.professor_class_specific[key]
                print(f"✓ Deleted preference for {prof} in {course_id}")
            
            save_all_preferences_to_db(DB_CONN)
        else:
            print("Invalid number.")
    except ValueError:
        print("Invalid input.")


def manage_gap_preferences() -> None:
    """Manage gap preferences."""
    print("\n===== Gap Preferences =====")
    print("\nNote: Gaps are automatically discovered when you create schedules.")
    print("After creating schedules, you can set preferences for different gap types.")
    
    if not user_preferences.gap_score_map:
        print("\nNo gap preferences set yet.")
        print("Create some schedules first, then return here to set gap preferences.")
        input("\nPress Enter to continue...")
        return
    
    while True:
        print("\n--- Current Gap Preferences ---")
        
        gap_list = list(user_preferences.gap_score_map.items())
        for idx, ((time_length, loc_start, loc_end), score) in enumerate(gap_list, start=1):
            duration_str = minutes_to_duration(time_length)
            print(f"{idx}. {duration_str} gap ({loc_start} → {loc_end}): {score}")
        
        print("\nOptions:")
        print(" 1. Modify gap preference")
        print(" 2. Delete gap preference")
        print(" 0. Back")
        
        choice = input("Enter your selection: ").strip()
        
        if choice == "1":
            modify_gap_preference(gap_list)
        elif choice == "2":
            delete_gap_preference(gap_list)
        elif choice == "0":
            return
        else:
            print("Invalid selection.")


def modify_gap_preference(gap_list: List[Tuple[Tuple[int, str, str], int]]) -> None:
    """Modify a gap preference."""
    if not gap_list:
        return
    
    choice = input("\nEnter gap number to modify: ").strip()
    try:
        idx = int(choice) - 1
        if 0 <= idx < len(gap_list):
            sig, old_score = gap_list[idx]
            time_length, loc_start, loc_end = sig
            
            duration_str = minutes_to_duration(time_length)
            desc = f"{duration_str} gap ({loc_start} → {loc_end})"
            
            score = prompt_for_score(desc)
            if score is not None:
                user_preferences.gap_score_map[sig] = score
                save_all_preferences_to_db(DB_CONN)
        else:
            print("Invalid number.")
    except ValueError:
        print("Invalid input.")


def delete_gap_preference(gap_list: List[Tuple[Tuple[int, str, str], int]]) -> None:
    """Delete a gap preference."""
    if not gap_list:
        return
    
    choice = input("\nEnter gap number to delete (or 'c' to cancel): ").strip()
    
    if choice.lower() == 'c':
        return
    
    try:
        idx = int(choice) - 1
        if 0 <= idx < len(gap_list):
            sig, score = gap_list[idx]
            del user_preferences.gap_score_map[sig]
            save_all_preferences_to_db(DB_CONN)
            print("✓ Deleted gap preference")
        else:
            print("Invalid number.")
    except ValueError:
        print("Invalid input.")


def change_scoring_mode() -> None:
    """Allow user to change the scoring mode."""
    print("\n===== Scoring Mode Settings =====")
    print(f"\nCurrent mode: {user_preferences.scoring_mode}")
    
    print("\nAvailable modes:")
    print(" 1. Basic Linear (equal steps: -4 to +4)")
    print(" 2. Basic Exponential (stronger extremes: -10 to +10)")
    print(" 3. Scale 1-5 (direct numbers)")
    print(" 4. Scale 0-10 (direct numbers)")
    print(" 5. Scale -10 to 10 (direct numbers)")
    print(" 0. Cancel")
    
    choice = input("Select mode: ").strip()
    
    mode_map = {
        "1": "basic_linear",
        "2": "basic_exponential",
        "3": "scale_1_5",
        "4": "scale_0_10",
        "5": "scale_neg10_10"
    }
    
    if choice in mode_map:
        user_preferences.scoring_mode = mode_map[choice]
        save_scoring_mode(DB_CONN, user_preferences.scoring_mode)
        print(f"✓ Scoring mode changed to: {mode_map[choice]}")
    elif choice == "0":
        return
    else:
        print("Invalid selection.")




# ===== Functions =====
def main_menu() -> int:
    """
    Main interactive menu.
    Prints all menu options.
    Calls other functions based on user selection.
    """




    while True:
        print("\n\n===== Main Menu =====")
        print("What would you like to do?")
        print(" 1. List Courses")
        print(" 2. Add Course")
        print(" 3. Edit Course")
        print(" 4. Delete Course")
        print(" 5. Edit Preferences")
        print(" 6. Create Schedules")
        print(" 0. Exit")




        choice = input("Enter your selection: ").strip()
        if not choice:
            print("Please enter a selection")
            continue




        try:
            selection = int(choice)
        except ValueError:
            print("Invalid entry. Please enter a valid number.")
            continue




        if selection < 0 or selection > 6:
            print("Invalid entry. Please enter a valid number. ")
            continue




        elif selection == 0:
            print("Goodbye")
            return 0




        elif selection == 1:
            display_courses()




        elif selection == 2:
            add_course()




        elif selection == 3:
            edit_course()




        elif selection == 4:
            delete_course()




        elif selection == 5:
            # Edit Preferences
            edit_preferences_menu()




        elif selection == 6:
            # Create Schedules
            create_schedules()


def display_courses(show_periods: bool = True):
    """
    Prints all courses and sections.
    """




    print("\n===== All Courses =====")
    if not courses:
        print("No courses have been added yet.")
        return




    for course_index, course in enumerate(courses, start=1):
        print(f"{course_index}. {course.title} ({course.course_id}) — {len(course.periods)} period(s)")
        if not show_periods:
            continue
        if not course.periods:
            print("    [no periods]")
            continue
        for section_index, period in enumerate(course.periods, start=1):
            print(f"    {section_index}. {period.period_id}")
            if not period.times:
                print("        [no times set]")
            for time_index, time in enumerate(period.times, start=1):
                days = ", ".join(time.days) if time.days else "TBA"
                extras: List[str] = []
                if time.location:
                    extras.append(time.location)
                if time.instructor:
                    extras.append(time.instructor)
                if time.class_type:
                    extras.append(f"[{time.class_type}]")
                extras_str = f" | {' - '.join(extras)}" if extras else ""
                print(
                    f"        Time {time_index}: {days}  |  {time.time_start} - {time.time_end}{extras_str}"
                )


def choose_course() -> int:
    """
    Prompt the user to pick a course by number from the global course list.
    Returns the selected course index. Returns -1 if canceled.
    """




    if not courses:
        print("There are no courses to choose from.")
        return -1




    print("Select a course from the list ('c' to cancel):")
    for idx, course in enumerate(courses, start=1):
        print(f"  {idx}. {course.title} ({course.course_id}) - {len(course.periods)} period(s)")




    while True:
        choice = input("Enter number of course (or 'c' to cancel): ").strip()
        if not choice:
            print("Please enter a number or 'c' to cancel.")
            continue
        if choice.lower() == "c":
            return -1
        if not choice.isdigit():
            print("Invalid entry. Please enter the numeric index shown (e.g. 1) or 'c' to cancel.")
            continue
        selected_index = int(choice)
        if 1 <= selected_index <= len(courses):
            return selected_index - 1
        print(f"Out of range. Enter a number between 1 and {len(courses)}, or 'c' to cancel.")


def add_course() -> None:
    """Add a new Course and optionally add sections immediately."""
    print("\n===== Add Course =====")




    title = input("Course Title: ").strip()
    if title.lower() == "c":
        print("Cancelled")
        return




    course_id = input("Course ID: ").strip()
    if course_id.lower() == "c":
        print("Cancelled")
        return




    course = Course(title, course_id)
    courses.append(course)
    print("Added course:", course.title, "-", course.course_id)




    if DB_CONN:
        save_course_to_db(DB_CONN, course)




    # Ask once if they want to add sections now; only accept 'y' or 'n'
    while True:
        resp = input("Add section(s) to this course now? (y/n): ").strip().lower()
        if resp == "y":
            # add_section handles adding multiple sections itself
            add_section(len(courses) - 1)
            break
        if resp == "n":
            break
        print("Please enter 'y' or 'n'.")


def add_section(course_index: Optional[int] = None) -> None:
    """
    Add one or more Periods to a course.
    If course_index is None, the user will be asked to choose a course.
    """
    print("\n===== Add Section =====")




    # Resolve course_index to local variable
    if course_index is None:
        selected_index = choose_course()
        if selected_index == -1:
            print("Add section cancelled.")
            return
        course_index_local = selected_index
    else:
        course_index_local = course_index




    # Validate index bounds (defensive)
    if course_index_local < 0 or course_index_local >= len(courses):
        print("Invalid course index.")
        return




    course = courses[course_index_local]




    while True:  # loop to allow multiple sections if user says 'y'
        print(f"\nAdding a section to: {course.title} ({course.course_id})")
        print("Enter 'c' at any prompt to cancel this section (and return to the caller).")




        # Section/period id
        while True:
            period_id = input("Section/Period ID (e.g. MATH101-A): ").strip()
            if not period_id:
                print("ID cannot be empty. Enter 'c' to cancel.")
                continue
            if period_id.lower() == "c":
                print("Cancelled adding section(s).")
                return
            break




        # Create Period object
        new_period = Period(period_id)
       
        # Now add time(s) to this period
        print(f"\nAdding time(s) to section {period_id}")
        add_time_to_period(new_period)
       
        # Add period to course
        course.add_period(new_period)
        if DB_CONN:
            if course.db_id is None:
                save_course_to_db(DB_CONN, course)
            save_period_to_db(DB_CONN, course, new_period)
        print(f"Added period {new_period} to course {course.title} ({course.course_id}).")




        # Ask explicitly and re-prompt until valid input
        while True:
            again = input("Add another section to this course? (y/n): ").strip().lower()
            if again == "y":
                break  # back to outer loop (add another)
            if again == "n":
                return
            if again == "c":
                print("Cancelled adding section(s).")
                return
            print("Please enter 'y' or 'n' (or 'c' to cancel).")


def add_time_to_period(period: Period) -> None:
    """
    Add one or more Time objects to a period.
    Allows for multiple meeting times (e.g., lecture + lab).
    """
    while True:
        print(f"\n--- Add a meeting time to Section: {period.period_id} ---")




        # Days
        raw_days = input("Days (comma or space separated, e.g. Mon,Wed or Tue Thu) [enter for TBA]: ").strip()
        days = _parse_days(raw_days)




        # Start time
        while True:
            time_start = input("Start time (HH:MM, 24-hour, e.g. 09:00) [enter for TBA]: ").strip()
            if time_start == "":
                time_start = ""
                break
            if not _valid_time_format(time_start):
                print("Invalid time format. Use H:MM or HH:MM (00:00 - 23:59), or enter nothing for TBA.")
                continue
            break




        # End time (only if start provided)
        time_end = ""
        if time_start:
            while True:
                time_end = input("End time (HH:MM, 24-hour, e.g. 10:15): ").strip()
                if not _valid_time_format(time_end):
                    print("Invalid time format. Use H:MM or HH:MM (00:00 - 23:59).")
                    continue
                # chronological check
                sh, sm = map(int, time_start.split(":"))
                eh, em = map(int, time_end.split(":"))
                if (eh * 60 + em) <= (sh * 60 + sm):
                    print("End time must be after start time.")
                    continue
                break




        # Optional details
        location = input("Location (optional, press Enter to skip): ").strip()
        instructor = input("Instructor (optional, press Enter to skip): ").strip()
       
        # NEW: Class type
        print("\nClass type:")
        print("  1. In-Person")
        print("  2. Online")
        print("  3. Hybrid")
        print("  (leave blank to skip)")
        class_type_choice = input("Selection: ").strip()
       
        class_type = ""
        if class_type_choice == "1":
            class_type = "In-Person"
        elif class_type_choice == "2":
            class_type = "Online"
        elif class_type_choice == "3":
            class_type = "Hybrid"




        # Create Time object and add it to period
        new_time = Time(days, time_start, time_end, location, instructor, class_type)
        period.add_time(new_time)
        if DB_CONN and period.db_id is not None:
            save_time_to_db(DB_CONN, period, new_time)
        print(f"Added time: {new_time}")




        # Ask if they want to add another time
        while True:
            again = input("Add another meeting time to this section? (y/n): ").strip().lower()
            if again == "y":
                break  # back to outer loop
            if again == "n":
                #print("Finished adding times.")
                return
            print("Please enter 'y' or 'n'.")


def choose_section_index(course: Course) -> int:
    """
    Prompt the user to pick a section index from course.periods.
    Returns 0-based index, or -1 if cancelled/back.
    """
    if not course.periods:
        print("This course has no sections.")
        return -1
    print(f"Select a section of {course.title} ({course.course_id}) ('c' to cancel):")
    for index, p in enumerate(course.periods, start=1):
        time_summary = f"{len(p.times)} time(s)"
        print(f"  {index}. {p.period_id} - {time_summary}")
    while True:
        choice = input("Enter section number (or 'c' to cancel): ").strip()
        if not choice:
            print("Enter a number or 'c' to cancel.")
            continue
        if choice.lower() == "c":
            return -1
        if not choice.isdigit():
            print("Please enter a numeric index (e.g. 1).")
            continue
        selection = int(choice)
        if 1 <= selection <= len(course.periods):
            return selection - 1
        print(f"Out of range. Enter 1..{len(course.periods)} or 'c' to cancel.")


def edit_course() -> None:
    """
    Edit a selected course (title, course_id) and its sections (periods).
    """
    course_index = choose_course()
    if course_index == -1:
        print("Edit cancelled or no courses.")
        return




    course = courses[course_index]
    while True:
        print(f"\n--- Editing Course: {course.title} ({course.course_id}) ---")
        print(" 1) Edit course title")
        print(" 2) Edit course id")
        print(" 3) Edit sections")
        print(" 4) Add section")
        print(" 5) Delete course")
        print(" 0) Back")
        selection1 = input("Selection: ").strip().lower()




        if not selection1:
            print("Please choose an option.")
            continue
        if selection1 == "0":
            print("Returning to main menu.")
            return




        if selection1 == "1":
            new_title = input(f"New title (current: {course.title}) [enter to cancel]: ").strip()
            if not new_title:
                print("Title edit cancelled.")
            else:
                course.title = new_title
                if DB_CONN:
                    save_course_to_db(DB_CONN, course)
                print("Title updated.")
            continue




        if selection1 == "2":
            new_id = input(f"New id (current: {course.course_id}) [enter to cancel]: ").strip()
            if not new_id:
                print("ID edit cancelled.")
            else:
                course.course_id = new_id
                if DB_CONN:
                    save_course_to_db(DB_CONN, course)
                print("ID updated.")
            continue




        if selection1 == "3":
            # Edit existing sections
            if not course.periods:
                print("Course has no sections. Use 'Add section' to create one.")
                continue




            section_index = choose_section_index(course)
            if section_index == -1:
                print("Section selection cancelled.")
                continue




            period = course.periods[section_index]
            # section edit submenu
            edit_period_menu(course, period, section_index)
            continue




        if selection1 == "4":
            # Add a section directly to this course
            add_section(course_index)
            continue




        if selection1 == "5":
            confirm = input(f"Delete entire course '{course.title}'? Type 'delete' to confirm: ").strip().lower()
            if confirm == "delete":
                if DB_CONN and course.db_id is not None:
                    try:
                        delete_course_db(DB_CONN, course)
                    except Exception as e:
                        print("Warning: failed to delete course from DB:", e)




                del courses[course_index]
                print("Course deleted.")
                return
            print("Deletion cancelled.")
            continue




        print("Unknown option; choose 0-5.")


def edit_period_menu(course: Course, period: Period, section_index: int) -> None:
    """
    Edit menu for a specific period/section.
    """
    while True:
        print(f"\n--- Editing Section: {period.period_id} ---")
        print(f"  {len(period.times)} time(s)")
        print(" 1) Edit section id")
        print(" 2) View/edit times")
        print(" 3) Add time to this section")
        print(" 4) Delete this section")
        print(" 0) Back to course menu")
        selection2 = input("Selection: ").strip().lower()
        if not selection2:
            print("Please choose an option.")
            continue
        if selection2 == "0":
            break
        if selection2 == "1":
            new_pid = input(f"New section id (current: {period.period_id}) [enter to cancel]: ").strip()
            if new_pid:
                period.period_id = new_pid
                if DB_CONN:
                    if course.db_id is None:
                        save_course_to_db(DB_CONN, course)
                    save_period_to_db(DB_CONN, course, period)
                print("Section id updated.")
            else:
                print("Cancelled.")
            continue
        if selection2 == "2":
            # View/edit times
            edit_times_menu(period)
            continue
        if selection2 == "3":
            # Add more times to this period
            add_time_to_period(period)
            continue
        if selection2 == "4":
            confirm = input("Delete this section? Type 'yes' to confirm: ").strip().lower()
            if confirm == "yes":
                if DB_CONN and period.db_id is not None:
                    try:
                        delete_period_db(DB_CONN, period)
                    except Exception as e:
                        print("Warning: failed to delete period from DB:", e)
                del course.periods[section_index]
                print("Section deleted.")
                break  # back to course menu
            print("Deletion cancelled.")
            continue




        print("Unknown option; choose 0-4.")


def edit_times_menu(period: Period) -> None:
    """
    View and edit individual times within a period.
    """
    while True:
        print(f"\n--- Times for Section: {period.period_id} ---")
        if not period.times:
            print("No times set for this section.")
            print(" 1) Add a time")
            print(" 0) Back")
            selection = input("Selection: ").strip()
            if selection == "0":
                return
            if selection == "1":
                add_time_to_period(period)
                continue
            print("Unknown option.")
            continue




        for idx, time in enumerate(period.times, start=1):
            days_str = ", ".join(time.days) if time.days else "TBA"
            type_str = f" [{time.class_type}]" if time.class_type else ""
            print(f"  {idx}. {days_str}  |  {time.time_start} - {time.time_end}{type_str}")
            if time.location:
                print(f"      Location: {time.location}")
            if time.instructor:
                print(f"      Instructor: {time.instructor}")




        print("\nOptions:")
        print(" 1) Edit a time")
        print(" 2) Delete a time")
        print(" 3) Add another time")
        print(" 0) Back")




        selection = input("Selection: ").strip()
        if selection == "0":
            return
        if selection == "1":
            # Edit time
            time_idx = input(f"Enter time number to edit (1-{len(period.times)}): ").strip()
            if not time_idx.isdigit():
                print("Invalid selection.")
                continue
            time_idx_int = int(time_idx) - 1
            if time_idx_int < 0 or time_idx_int >= len(period.times):
                print("Out of range.")
                continue
            edit_single_time(period.times[time_idx_int])
            continue
        if selection == "2":
            # Delete time
            time_idx = input(f"Enter time number to delete (1-{len(period.times)}): ").strip()
            if not time_idx.isdigit():
                print("Invalid selection.")
                continue
            time_idx_int = int(time_idx) - 1
            if time_idx_int < 0 or time_idx_int >= len(period.times):
                print("Out of range.")
                continue
            confirm = input("Delete this time? Type 'yes' to confirm: ").strip().lower()
            if confirm == "yes":
                deleted_time = period.times[time_idx_int]
                if DB_CONN and deleted_time.db_id is not None:
                    try:
                        delete_time_db(DB_CONN, deleted_time)
                    except Exception as e:
                        print("Warning: failed to delete time from DB:", e)
                del period.times[time_idx_int]
                print("Time deleted.")
            else:
                print("Deletion cancelled.")
            continue
        if selection == "3":
            add_time_to_period(period)
            continue
        print("Unknown option.")


def edit_single_time(time: Time) -> None:
    """
    Edit individual fields of a Time object.
    """
    while True:
        days_str = ", ".join(time.days) if time.days else "TBA"
        print(f"\n--- Editing Time ---")
        print(f"  Days: {days_str}")
        print(f"  Start: {time.time_start}")
        print(f"  End: {time.time_end}")
        print(f"  Location: {time.location}")
        print(f"  Instructor: {time.instructor}")
        print(f"  Class Type: {time.class_type if time.class_type else '(not set)'}")
        print("\nOptions:")
        print(" 1) Edit days")
        print(" 2) Edit start time")
        print(" 3) Edit end time")
        print(" 4) Edit location")
        print(" 5) Edit instructor")
        print(" 6) Edit class type")
        print(" 0) Back")




        selection = input("Selection: ").strip()
        if selection == "0":
            return
        if selection == "1":
            raw = input(f"New days (current: {days_str}), e.g. Mon,Wed [enter to cancel]: ").strip()
            if raw:
                days = _parse_days(raw)
                time.days = days
                if DB_CONN and time.db_id is not None:
                    save_time_to_db(DB_CONN, None, time)
                print("Days updated.")
            else:
                print("Cancelled.")
            continue
        if selection == "2":
            new_start = input(f"New start time (current: {time.time_start}) [H:MM or empty to set TBA]: ").strip()
            if new_start == "":
                time.time_start = ""
                if DB_CONN and time.db_id is not None:
                    save_time_to_db(DB_CONN, None, time)
                print("Start time set to TBA.")
                continue
            if not _valid_time_format(new_start):
                print("Invalid time format. Edit cancelled.")
                continue
            time.time_start = new_start
            if DB_CONN and time.db_id is not None:
                save_time_to_db(DB_CONN, None, time)
            print("Start time updated.")
            continue
        if selection == "3":
            new_end = input(f"New end time (current: {time.time_end}) [H:MM or empty to set TBA]: ").strip()
            if new_end == "":
                time.time_end = ""
                if DB_CONN and time.db_id is not None:
                    save_time_to_db(DB_CONN, None, time)
                print("End time set to TBA.")
                continue
            if not _valid_time_format(new_end):
                print("Invalid time format. Edit cancelled.")
                continue
            # if start present, check chronological order
            if time.time_start and new_end:
                try:
                    sh, sm = map(int, time.time_start.split(":"))
                    eh, em = map(int, new_end.split(":"))
                    if (eh * 60 + em) <= (sh * 60 + sm):
                        print("End time must be after start time. Edit cancelled.")
                        continue
                except Exception:
                    # if time parsing fails, skip chronological check
                    pass
            time.time_end = new_end
            if DB_CONN and time.db_id is not None:
                save_time_to_db(DB_CONN, None, time)
            print("End time updated.")
            continue
        if selection == "4":
            new_loc = input(f"New location (current: {time.location}) [enter to cancel]: ").strip()
            if new_loc:
                time.location = new_loc
                if DB_CONN and time.db_id is not None:
                    save_time_to_db(DB_CONN, None, time)
                print("Location updated.")
            else:
                print("Cancelled.")
            continue
        if selection == "5":
            new_instr = input(f"New instructor (current: {time.instructor}) [enter to cancel]: ").strip()
            if new_instr:
                time.instructor = new_instr
                if DB_CONN and time.db_id is not None:
                    save_time_to_db(DB_CONN, None, time)
                print("Instructor updated.")
            else:
                print("Cancelled.")
            continue
        if selection == "6":
            print(f"\nCurrent class type: {time.class_type if time.class_type else '(not set)'}")
            print("  1. In-Person")
            print("  2. Online")
            print("  3. Hybrid")
            print("  4. Clear (no class type)")
            print("  0. Cancel")
            class_type_choice = input("Selection: ").strip()
           
            if class_type_choice == "1":
                time.class_type = "In-Person"
            elif class_type_choice == "2":
                time.class_type = "Online"
            elif class_type_choice == "3":
                time.class_type = "Hybrid"
            elif class_type_choice == "4":
                time.class_type = ""
            elif class_type_choice == "0":
                print("Cancelled.")
                continue
            else:
                print("Invalid selection.")
                continue
           
            if DB_CONN and time.db_id is not None:
                save_time_to_db(DB_CONN, None, time)
            print("Class type updated.")
            continue
        print("Unknown option; choose 0-6.")


def delete_course() -> None:
    """
    Allow the user to delete a whole course or a single section from a chosen course.
    """
    course_index = choose_course()
    if course_index == -1:
        print("Delete cancelled or no courses.")
        return




    course = courses[course_index]
    while True:
        print(f"\n--- Delete: {course.title} ({course.course_id}) ---")
        print(" 1) Delete entire course")
        print(" 2) Delete a section from this course")
        print(" 0) Cancel / Back")
        selection = input("Selection: ").strip().lower()




        if not selection:
            print("Please choose an option.")
            continue
        if selection == "0":
            print("Cancelled.")
            return




        if selection == "1":
            confirm = input(f"Delete the entire course '{course.title}'? Type 'delete' to confirm: ").strip().lower()
            if confirm == "delete":
                if DB_CONN and course.db_id is not None:
                    try:
                        delete_course_db(DB_CONN, course)
                    except Exception as e:
                        print("Warning: failed to delete course from DB:", e)




                del courses[course_index]
                print(f"Course '{course.title}' deleted.")
                return
            print("Deletion cancelled.")
            continue




        if selection == "2":
            if not course.periods:
                print("This course has no sections to delete.")
                continue
            index_section = choose_section_index(course)
            if index_section == -1:
                print("Section deletion cancelled.")
                continue
            p = course.periods[index_section]
            confirm = input(f"Delete section '{p.period_id}'? Type 'yes' to confirm: ").strip().lower()
            if confirm == "yes":
                if DB_CONN and p.db_id is not None:
                    try:
                        delete_period_db(DB_CONN, p)
                    except Exception as e:
                        print("Warning: failed to delete period from DB:", e)
                del course.periods[index_section]
                print(f"Deleted section '{p.period_id}' from {course.title}.")
            else:
                print("Deletion cancelled.")
            continue




        print("Unknown option; choose 0-2.")


def create_schedules():
    """
    Generate all possible valid schedules from the available courses.
    Uses depth-first search to explore all combinations.
    """
    print("\n===== Create Schedules =====")




    # Check if we have courses to work with
    if not courses:
        print("No courses available. Please add courses first.")
        return




    # Check if all courses have at least one period
    courses_without_periods = [c for c in courses if not c.periods]
    if courses_without_periods:
        print("Warning: The following courses have no periods/sections:")
        for c in courses_without_periods:
            print(f"  - {c.title} ({c.course_id})")
        print("\nThese courses will be skipped in schedule generation.")




    # Filter to only courses with periods
    valid_courses = [c for c in courses if c.periods]
    if not valid_courses:
        print("No courses with periods available. Please add sections to courses first.")
        return




    print(f"\nGenerating schedules from {len(valid_courses)} course(s)...")
    print("Courses included:")
    for c in valid_courses:
        print(f"  - {c.title} ({c.course_id}): {len(c.periods)} period(s)")




    # List to store all valid schedules
    all_schedules: List[Schedule] = []




    # Start the recursive generation
    # current_path is a list of Period objects (one per course)
    select(all_schedules, [], 0, valid_courses)




    # Display results
    if not all_schedules:
        print("\nNo valid schedules found.")
        print("This could be because all combinations have time conflicts.")
    else:
        print(f"\n✓ Found {len(all_schedules)} valid schedule(s)!")
       
        # Calculate gaps for all schedules
        print("\nCalculating gaps between classes...")
        for schedule in all_schedules:
            calculate_gaps_for_schedule(schedule)
        
        # Discover new gap types and add to preferences if not already present
        discover_gap_types(all_schedules)
        
        # Sort schedules by score
        print("Scoring and ranking schedules...")
        all_schedules = sort_schedules(all_schedules)
        
        print(f"✓ Schedules ranked! (Score range: {all_schedules[0].score} to {all_schedules[-1].score})")



        # Ask if user wants to view them
        while True:
            choice = input("\nView schedules? (y/n): ").strip().lower()
            if choice == "y":
                display_all_schedules(all_schedules, valid_courses)
                break
            elif choice == "n":
                print("Schedules generated but not displayed.")
                break
            else:
                print("Please enter 'y' or 'n'.")



def discover_gap_types(schedules: List[Schedule]) -> None:
    """
    Discover all unique gap types from generated schedules.
    Add any new gap types to user_preferences.gap_score_map with default score of 0.
    
    Args:
        schedules: List of schedules to analyze for gaps
    """
    discovered_sigs = set()
    
    for schedule in schedules:
        for gap in schedule.gaps:
            sig = gap.get_signature()
            discovered_sigs.add(sig)
    
    # Add new gap types with default score of 0
    new_count = 0
    for sig in discovered_sigs:
        if sig not in user_preferences.gap_score_map:
            user_preferences.gap_score_map[sig] = 0
            new_count += 1
    
    if new_count > 0:
        save_all_preferences_to_db(DB_CONN)
        print(f"Discovered {new_count} new gap type(s). Set preferences in Edit Preferences menu.")


def select(schedule_list: List[Schedule], current_path: List[Period],
           current_iteration: int, valid_courses: List[Course]) -> None:
    """
    Recursive function to find all valid schedules.




    Args:
        schedule_list: List to store all valid complete schedules
        current_path: Current partial schedule (list of Period objects)
        current_iteration: Current course index we're selecting from
        valid_courses: List of courses with periods to schedule
    """
    # Base case: if current_path is invalid (has conflicts), stop this branch
    if current_path and not is_valid_schedule(current_path):
        return




    # Base case: if we've selected a period for all courses, we have a complete schedule
    if current_iteration >= len(valid_courses):
        # Create a new Schedule object and add all periods to it
        new_schedule = Schedule()
        for period in current_path:
            new_schedule.add_period(period)
        schedule_list.append(new_schedule)
        return




    # Recursive case: try each period from the current course
    current_course = valid_courses[current_iteration]




    # Try each period (section) of the current course
    for period in current_course.periods:
        # Create new path with this period added
        current_path_new = current_path + [period]




        # Recurse to select from the next course
        select(schedule_list, current_path_new, current_iteration + 1, valid_courses)


def display_all_schedules(schedules: List[Schedule], courses_used: List[Course]) -> None:
    """
    Display all generated schedules in a readable format.
    """
    if not schedules:
        print("No schedules to display.")
        return




    for idx, schedule in enumerate(schedules, start=1):
        print(f"\n{'='*60}")
        print(f"Schedule #{idx} (Score: {schedule.score})")
        print(f"{'='*60}")




        # Group periods by course for clearer display
        for course in courses_used:
            # Find which period from this course is in this schedule
            for period in schedule.order:
                # Check if this period belongs to this course
                if period in course.periods:
                    print(f"{course.title} ({course.course_id})")
                    print(f"  Section: {period.period_id}")
                   
                    # Display all times for this period
                    for time_idx, time in enumerate(period.times, start=1):
                        days = ", ".join(time.days) if time.days else "TBA"
                        type_str = f" [{time.class_type}]" if time.class_type else ""
                        print(f"    Time {time_idx}: {days}  |  {time.time_start} - {time.time_end}{type_str}")
                        if time.location:
                            print(f"              Location: {time.location}")
                        if time.instructor:
                            print(f"              Instructor: {time.instructor}")
                    print()  # blank line
                    break
       
        # Display gaps
        if schedule.gaps:
            print("Gaps between classes:")
            for gap_idx, gap in enumerate(schedule.gaps, start=1):
                duration_str = minutes_to_duration(gap.time_length)
                print(f"  Gap {gap_idx}: {gap.time_start} - {gap.time_end} ({duration_str})")
                if gap.location_start or gap.location_end:
                    print(f"         From: {gap.location_start or 'N/A'} → To: {gap.location_end or 'N/A'}")
                if gap.score != 0:
                    print(f"         Score: {gap.score:+d}")
            print()




    print(f"{'='*60}")
    print(f"Total: {len(schedules)} valid schedule(s)")
    print(f"{'='*60}")


def display_schedule():
    """
    Display a single schedule (kept for potential future use).
    Currently, display_all_schedules() handles the display after generation.
    """
    # This function can be expanded if you want to let users
    # save and reload specific schedules later
    print("Single schedule display: not yet implemented")
    print("Use 'Create Schedules' to generate and view all valid schedules.")


def load_all_from_db(conn: sqlite3.Connection) -> None:
    """
    Populate the global `courses` list from the DB.
    Clears current `courses` and loads data.
    """
    global courses
    courses = []




    cur = conn.cursor()
    cur.execute("SELECT id, title, course_code FROM courses ORDER BY id")
    course_rows = cur.fetchall()
    for crow in course_rows:
        course_obj = Course(title=crow["title"], course_id=crow["course_code"], db_id=crow["id"])
       
        # load periods for this course
        cur.execute(
            "SELECT id, period_code FROM periods WHERE course_id=? ORDER BY id",
            (crow["id"],)
        )
        for prow in cur.fetchall():
            p = Period(period_id=prow["period_code"], db_id=prow["id"])
           
            # load times for this period
            cur.execute(
                "SELECT id, days, time_start, time_end, location, instructor, class_type FROM times WHERE period_id=? ORDER BY id",
                (prow["id"],)
            )
            for trow in cur.fetchall():
                days = _deserialize_days(trow["days"] or "")
                t = Time(
                    days=days,
                    time_start=trow["time_start"] or "",
                    time_end=trow["time_end"] or "",
                    location=trow["location"] or "",
                    instructor=trow["instructor"] or "",
                    class_type=trow["class_type"] or "",
                    db_id=trow["id"]
                )
                p.add_time(t)
           
            course_obj.add_period(p)
        courses.append(course_obj)


def save_course_to_db(conn: sqlite3.Connection, course: Course) -> int:
    """Insert course into DB if no db_id, otherwise update. Return db id."""
    cur = conn.cursor()
    if course.db_id is None:
        cur.execute("INSERT INTO courses (title, course_code) VALUES (?, ?)", (course.title, course.course_id))
        course.db_id = cur.lastrowid
    else:
        cur.execute("UPDATE courses SET title=?, course_code=? WHERE id=?", (course.title, course.course_id, course.db_id))
    conn.commit()
    return course.db_id


def delete_course_db(conn: sqlite3.Connection, course: Course) -> None:
    if course.db_id is None:
        return
    cur = conn.cursor()
    cur.execute("DELETE FROM courses WHERE id=?", (course.db_id,))
    conn.commit()
    course.db_id = None


def save_period_to_db(conn: sqlite3.Connection, course: Course, period: Period) -> int:
    """Insert or update a period. Return db id."""
    cur = conn.cursor()
    if period.db_id is None:
        cur.execute(
            "INSERT INTO periods (course_id, period_code) VALUES (?, ?)",
            (course.db_id, period.period_id)
        )
        period.db_id = cur.lastrowid
    else:
        cur.execute(
            "UPDATE periods SET period_code=? WHERE id=?",
            (period.period_id, period.db_id)
        )
    conn.commit()
   
    # Save all times associated with this period
    for time in period.times:
        save_time_to_db(conn, period, time)
   
    return period.db_id


def delete_period_db(conn: sqlite3.Connection, period: Period) -> None:
    if period.db_id is None:
        return
    cur = conn.cursor()
    cur.execute("DELETE FROM periods WHERE id=?", (period.db_id,))
    conn.commit()
    period.db_id = None


def save_time_to_db(conn: sqlite3.Connection, period: Optional[Period], time: Time) -> int:
    """Insert or update a time. Return db id."""
    cur = conn.cursor()
    days_str = _serialize_days(time.days)
   
    if time.db_id is None:
        # Need period to know which period_id to use
        if period is None or period.db_id is None:
            raise ValueError("Cannot save new time without associated period")
        cur.execute(
            "INSERT INTO times (period_id, days, time_start, time_end, location, instructor, class_type) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (period.db_id, days_str, time.time_start, time.time_end, time.location, time.instructor, time.class_type)
        )
        time.db_id = cur.lastrowid
    else:
        cur.execute(
            "UPDATE times SET days=?, time_start=?, time_end=?, location=?, instructor=?, class_type=? WHERE id=?",
            (days_str, time.time_start, time.time_end, time.location, time.instructor, time.class_type, time.db_id)
        )
    conn.commit()
    return time.db_id


def delete_time_db(conn: sqlite3.Connection, time: Time) -> None:
    if time.db_id is None:
        return
    cur = conn.cursor()
    cur.execute("DELETE FROM times WHERE id=?", (time.db_id,))
    conn.commit()
    time.db_id = None




if __name__ == "__main__":
    print("Welcome to the Schedule Algorithm")




    # open DB, init schema, and load into memory
    conn = open_db()
    conn.execute("PRAGMA foreign_keys = ON;")
    init_db(conn)
    load_all_from_db(conn)
    load_all_preferences_from_db(conn)  # Load all user preferences from database




    # expose connection to module-level helpers via DB_CONN
    DB_CONN = conn




    try:
        main_menu()
    except KeyboardInterrupt:
        print("\nInterrupted — exiting.")
    finally:
        conn.close()




    print("Thank you for using the Schedule Algorithm")
