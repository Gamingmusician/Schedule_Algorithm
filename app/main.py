"""
Schedule Algorithm
"""

from typing import List, Sequence, Optional, Tuple, Any
import re

import sqlite3
import os


# ===== Data Classes =====
class Period:
    def __init__(
        self, 
        period_id: str,
        days: Sequence[str], 
        time_start: str, 
        time_end: str, 
        location: str = "", 
        instructor: str = "",
        db_id: Optional[int] = None
    ):
        self.period_id = period_id
        self.days = list(days)
        self.time_start = time_start
        self.time_end = time_end
        self.location = location
        self.instructor = instructor
        self.db_id = db_id

    def __repr__(self) -> str:
        days = ','.join(self.days)
        return f"Period(id={self.period_id!r}, days=[{days}], {self.time_start}-{self.time_end})"


class Course:
    def __init__(
        self, 
        title: str, 
        course_id: str,
        db_id: Optional[int] = None
    ):
        self.title = title
        self.course_id = course_id
        self.periods: List[Period] = []
        self.db_id = db_id

    def add_period(self, period: Period) -> None:
        self.periods.append(period)

    def __repr__(self):
        return f"Course(title={self.title!r}, course_id={self.course_id!r}, periods={len(self.periods)})"


class Schedule:
    def __init__(
        self
    ):
        self.order: List[Period] = []
    
    def add_period(self, period: Period) -> None:
        self.order.append(period)


# Global list of courses
courses: List[Course] = []


# DB
DB_FILE = os.path.join(os.path.dirname(__file__), "schedule.db")

def _serialize_days(days: List[str]) -> str:
    return ",".join(days)

def _deserialize_days(raw:str) -> List[str]:
    if not raw:
        return []
    return [p for p in raw.split(",") if p]


# ===== Helper Functions =====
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


def periods_conflict(period1: Period, period2: Period) -> bool:
    """
    Check if two periods have a scheduling conflict.
    Returns True if they overlap on any day and have overlapping times.
    """
    # If either period has no days or no times, they can't conflict
    if not period1.days or not period2.days:
        return False
    if not period1.time_start or not period1.time_end:
        return False
    if not period2.time_start or not period2.time_end:
        return False
    
    # Check if they share any days
    shared_days = set(period1.days) & set(period2.days)
    if not shared_days:
        return False
    
    # They share at least one day, now check time overlap
    # Convert times to minutes for easier comparison
    p1_start = time_to_minutes(period1.time_start)
    p1_end = time_to_minutes(period1.time_end)
    p2_start = time_to_minutes(period2.time_start)
    p2_end = time_to_minutes(period2.time_end)
    
    # Check if time ranges overlap
    # Two ranges [a,b] and [c,d] overlap if: a < d AND c < b
    return p1_start < p2_end and p2_start < p1_end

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


def open_db(path: str = DB_FILE) -> sqlite3.Connection:
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    return conn

def init_db(conn: sqlite3.Connection) -> None:
    """Create tables if they don't exist."""
    cur = conn.cursor()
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
        days TEXT,
        time_start TEXT,
        time_end TEXT,
        location TEXT,
        instructor TEXT,
        FOREIGN KEY(course_id) REFERENCES courses(id) ON DELETE CASCADE
    );
    """)
    conn.commit()

# module-level connection (will be created in __main__)
DB_CONN: Optional[sqlite3.Connection] = None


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
            print("Edit preferences: (not implemented yet)")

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
            days = ", ".join(period.days) if period.days else ""
            extras: List[str] = []
            if getattr(period, "location", ""):
                extras.append(period.location)
            if getattr(period, "instructor", ""):
                extras.append(period.instructor)
            extras_str = f" | {' - '.join(extras)}" if extras else ""
            print(
                f"    {section_index}. {period.period_id}  |  {days}  |  {period.time_start} - {period.time_end}{extras_str}"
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

        # Days
        raw_days = input("Days (comma or space separated, e.g. Mon,Wed or Tue Thu) [enter for TBA]: ").strip()
        if raw_days.lower() == "c":
            print("Cancelled adding section(s).")
            return
        days = _parse_days(raw_days)

        # Start time
        while True:
            time_start = input("Start time (HH:MM, 24-hour, e.g. 09:00) [enter for TBA]: ").strip()
            if time_start.lower() == "c":
                print("Cancelled adding section(s).")
                return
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
                if time_end.lower() == "c":
                    print("Cancelled adding section(s).")
                    return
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
        if location.lower() == "c":
            print("Cancelled adding section(s).")
            return
        instructor = input("Instructor (optional, press Enter to skip): ").strip()
        if instructor.lower() == "c":
            print("Cancelled adding section(s).")
            return

        # Create Period object and add it to course
        new_period = Period(period_id, days, time_start, time_end, location, instructor)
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
        days = ", ".join(p.days) if getattr(p, "days", None) else "TBA"
        print(f"  {index}. {p.period_id} | {days} | {p.time_start} - {p.time_end}")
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
            while True:
                days_str = ", ".join(period.days) if getattr(period, "days", None) else "TBA"
                print(f"\n--- Editing Section {section_index+1}: {period.period_id} ---")
                print(
                    f"  Current: days={days_str}, start={period.time_start}, end={period.time_end}, "
                    f"loc={period.location}, instr={period.instructor}"
                )
                print(" 1) Edit section id")
                print(" 2) Edit days")
                print(" 3) Edit start time")
                print(" 4) Edit end time")
                print(" 5) Edit location")
                print(" 6) Edit instructor")
                print(" 7) Delete this section")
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
                    raw = input(f"New days (current: {days_str}), e.g. Mon,Wed (enter to cancel): ").strip()
                    if not raw:
                        print("Cancelled.")
                        continue
                    days = _parse_days(raw)
                    period.days = days
                    if DB_CONN:
                        if course.db_id is None:
                            save_couse_to_db(DB_CONN, course)
                        save_period_to_db(DB_CONN, course, period)
                    print("Days updated.")
                    continue
                if selection2 == "3":
                    new_start = input(
                        f"New start time (current: {period.time_start}) [H:MM or empty to set TBA]: "
                    ).strip()
                    if new_start.lower() == "c" or new_start == "":
                        print("Start time edit cancelled or set to TBA.")
                        if new_start == "":
                            period.time_start = ""
                            if DB_CONN:
                                if course.db_id is None:
                                    save_course_to_db(DB_CONN, course)
                                save_period_to_db(DB_CONN, course, period)
                        continue
                    if not _valid_time_format(new_start):
                        print("Invalid time format. Edit cancelled.")
                        continue
                    period.time_start = new_start
                    if DB_CONN:
                        if course.db_id is None:
                            save_course_to_db(DB_CONN, course)
                        save_period_to_db(DB_CONN, course, period)
                    print("Start time updated.")
                    continue
                if selection2 == "4":
                    new_end = input(
                        f"New end time (current: {period.time_end}) [H:MM or empty to set TBA]: "
                    ).strip()
                    if new_end.lower() == "c" or new_end == "":
                        print("End time edit cancelled or set to TBA.")
                        if new_end == "":
                            period.time_end = ""
                            if DB_CONN:
                                if course.db_id is None:
                                    save_course_to_db(DB_CONN, course)
                                save_period_to_db(DB_CONN, course, period)
                        continue
                    if not _valid_time_format(new_end):
                        print("Invalid time format. Edit cancelled.")
                        continue
                    # if start present, check chronological order
                    if period.time_start and new_end:
                        try:
                            sh, sm = map(int, period.time_start.split(":"))
                            eh, em = map(int, new_end.split(":"))
                            if (eh * 60 + em) <= (sh * 60 + sm):
                                print("End time must be after start time. Edit cancelled.")
                                continue
                        except Exception:
                            # if time parsing fails, skip chronological check
                            pass
                    period.time_end = new_end
                    if DB_CONN:
                        if course.db_id is None:
                            save_course_to_db(DB_CONN, course)
                        save_period_to_db(DB_CONN, course, period)
                    print("End time updated.")
                    continue
                if selection2 == "5":
                    new_loc = input(f"New location (current: {period.location}) [enter to cancel]: ").strip()
                    if new_loc:
                        period.location = new_loc
                        if DB_CONN:
                            if course.db_id is None:
                                save_course_to_db(DB_CONN, course)
                            save_period_to_db(DB_CONN, course, period)
                        print("Location updated.")
                    else:
                        print("Cancelled.")
                    continue
                if selection2 == "6":
                    new_instr = input(f"New instructor (current: {period.instructor}) [enter to cancel]: ").strip()
                    if new_instr:
                        period.instructor = new_instr
                        if DB_CONN:
                            if course.db_id is None:
                                save_course_to_db(DB_CONN, course)
                            save_period_to_db(DB_CONN, course, period)
                        print("Instructor updated.")
                    else:
                        print("Cancelled.")
                    continue
                if selection2 == "7":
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

                print("Unknown option; choose 0-7.")
            continue  # back to course menu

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
        print(f"Schedule #{idx}")
        print(f"{'='*60}")
        
        # Group periods by course for clearer display
        for course in courses_used:
            # Find which period from this course is in this schedule
            for period in schedule.order:
                # Check if this period belongs to this course
                if period in course.periods:
                    days = ", ".join(period.days) if period.days else "TBA"
                    print(f"{course.title} ({course.course_id})")
                    print(f"  Section: {period.period_id}")
                    print(f"  Days: {days}")
                    print(f"  Time: {period.time_start} - {period.time_end}")
                    if period.location:
                        print(f"  Location: {period.location}")
                    if period.instructor:
                        print(f"  Instructor: {period.instructor}")
                    print()  # blank line
                    break
    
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
            "SELECT id, period_code, days, time_start, time_end, location, instructor FROM periods WHERE course_id=? ORDER BY id",
            (crow["id"],)
        )
        for prow in cur.fetchall():
            days = _deserialize_days(prow["days"] or "")
            p = Period(
                period_id=prow["period_code"],
                days=days,
                time_start=prow["time_start"] or "",
                time_end=prow["time_end"] or "",
                location=prow["location"] or "",
                instructor=prow["instructor"] or "",
                db_id=prow["id"]
            )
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
    days_str = _serialize_days(period.days)
    if period.db_id is None:
        cur.execute(
            "INSERT INTO periods (course_id, period_code, days, time_start, time_end, location, instructor) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (course.db_id, period.period_id, days_str, period.time_start, period.time_end, period.location, period.instructor)
        )
        period.db_id = cur.lastrowid
    else:
        cur.execute(
            "UPDATE periods SET period_code=?, days=?, time_start=?, time_end=?, location=?, instructor=? WHERE id=?",
            (period.period_id, days_str, period.time_start, period.time_end, period.location, period.instructor, period.db_id)
        )
    conn.commit()
    return period.db_id

def delete_period_db(conn: sqlite3.Connection, period: Period) -> None:
    if period.db_id is None:
        return
    cur = conn.cursor()
    cur.execute("DELETE FROM periods WHERE id=?", (period.db_id,))
    conn.commit()
    period.db_id = None



if __name__ == "__main__":
    print("Welcome to the Schedule Algorithm")

    # open DB, init schema, and load into memory
    conn = open_db()
    conn.execute("PRAGMA foreign_keys = ON;")
    init_db(conn)
    load_all_from_db(conn)

    # expose connection to module-level helpers via DB_CONN
    DB_CONN = conn   # <-- add this line

    try:
        main_menu()
    except KeyboardInterrupt:
        print("\nInterrupted — exiting.")
    finally:
        conn.close()

    print("Thank you for using the Schedule Algorithm")

