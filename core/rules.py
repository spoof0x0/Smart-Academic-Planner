"""
rules.py - the data models and the registration rules (phases 1-3).
"""
from dataclasses import dataclass, field


# ---------- Models (phase 1-2) ----------
@dataclass(frozen=True)
class Course:
    code: str
    name: str
    credits: int
    prereqs: frozenset       # codes of required courses (all of them are required)
    level: int | None        # None for electives
    semester: int | None     # 1 / 2 / 3 (summer) / None for electives
    kind: str                # required / elective_foreign_lang / elective_univ / elective_list1 / elective_list2
    min_credits: int = 0     # 60 / 90 / 110 for training and project courses


@dataclass
class Student:
    student_id: int
    name: str
    gpa: float                                    # entered by the student
    warnings: int = 0                             # current academic warnings
    passed: set = field(default_factory=set)      # codes of passed courses (includes 'improve' ones)
    failed: set = field(default_factory=set)      # codes of failed courses
    improve: set = field(default_factory=set)     # passed courses the student wants to retake (subset of passed)

    def earned_credits(self, courses):
        # Credits of passed courses (an improved course is counted once)
        return sum(courses[c].credits for c in self.passed)

    def remaining_required(self, courses):
        # Required courses the student has not passed yet
        return {c.code for c in courses.values()
                if c.kind == "required" and c.code not in self.passed}


# ---------- Data validation ----------
def validate_courses(courses):
    errors = []
    for c in courses.values():
        for p in c.prereqs:
            if p not in courses:
                errors.append(f"{c.code}: unknown prerequisite {p}")
    state = {}
    def dfs(u):
        if state.get(u) == 1:
            errors.append(f"Prerequisite cycle detected at {u}")
            return
        if state.get(u) == 2:
            return
        state[u] = 1
        for p in courses[u].prereqs:
            if p in courses:
                dfs(p)
        state[u] = 2
    for u in courses:
        dfs(u)
    req = sum(c.credits for c in courses.values() if c.kind == "required")
    if req != 129:
        errors.append(f"Required credits are {req}, expected 129")
    return errors


def validate_student(student, courses):
    errors = []
    if not 0 <= student.gpa <= 4:
        errors.append(f"GPA {student.gpa} is outside 0-4")
    if student.warnings < 0:
        errors.append("Warnings cannot be negative")
    for code in student.passed | student.failed | student.improve:
        if code not in courses:
            errors.append(f"Unknown course code {code}")
    for code in student.passed & student.failed:
        errors.append(f"{code} is entered as both passed and failed")
    for code in student.improve - student.passed:
        errors.append(f"{code} is marked for improvement but is not passed")
    for code in student.passed:
        if code in courses:
            for p in courses[code].prereqs:
                if p not in student.passed:
                    errors.append(f"{code} is passed but its prerequisite {p} is not")
    earned = sum(courses[c].credits for c in student.passed if c in courses)
    for code in student.passed:
        if code in courses and earned < courses[code].min_credits:
            errors.append(f"{code} needs {courses[code].min_credits} credits, student has {earned}")
    return errors


# ======================= Phase 3: registration rules =======================
# ---------- Rules taken from the bylaw ----------
# Article 17, Table 2: maximum registered hours by cumulative GPA
MAX_HOURS_BY_GPA = [(3.00, 21), (2.00, 18), (1.00, 14), (0.00, 12)]
MIN_HOURS = None                          # the bylaw gives no number for the minimum load; set it when known
SUMMER_MAX_COURSES = 2                    # Article 17: max 2 courses in summer
SUMMER_MAX_COURSES_GRADUATING = 3         # 3 courses if the student graduates in summer
SUMMER_FORBIDDEN = {"ELE401", "ELE402"}   # graduation projects cannot be registered in summer
MAX_IMPROVEMENT_COURSES = 5               # Article 26
DISMISSAL_TOTAL_WARNINGS = 8              # Article 28
# Number of elective slots in the study plan, per course kind
SLOT_LIMITS = {"elective_foreign_lang": 1, "elective_univ": 4,
               "elective_list1": 4, "elective_list2": 3}
# If True, a course is offered only in the term that matches its plan semester (1=fall, 2=spring, 3=summer).
# The bylaw does not say this explicitly, so it is off by default.
STRICT_OFFERING = False
TERM_NUMBER = {"fall": 1, "spring": 2, "summer": 3}


def max_credit_hours(gpa):
    for min_gpa, hours in MAX_HOURS_BY_GPA:
        if gpa >= min_gpa:
            return hours
    return MAX_HOURS_BY_GPA[-1][1]


@dataclass
class RegistrationResult:
    course_errors: dict = field(default_factory=dict)   # course code -> list of reasons
    plan_errors: list = field(default_factory=list)     # problems with the selection as a whole
    notes: list = field(default_factory=list)           # non-blocking remarks
    total_credits: int = 0
    max_credits: int = 0

    @property
    def valid(self):
        return not self.course_errors and not self.plan_errors


def check_course(student, course, term, earned):
    # Returns the list of reasons why this single course cannot be registered
    reasons = []

    # Already passed (retaking is allowed only for courses marked as 'improve')
    if course.code in student.passed and course.code not in student.improve:
        reasons.append("already passed (mark it as 'improve' to retake it)")

    # Article 22: all prerequisites must be passed before registration
    missing = sorted(course.prereqs - student.passed)
    if missing:
        reasons.append("missing prerequisites: " + ", ".join(missing))

    # Training and project courses need a minimum number of earned credits
    if earned < course.min_credits:
        reasons.append(f"needs {course.min_credits} earned credits, student has {earned}")

    # Article 17: graduation projects cannot be taken in the summer semester
    if term == "summer" and course.code in SUMMER_FORBIDDEN:
        reasons.append("graduation projects cannot be registered in the summer semester")

    # Courses placed in the summer semester of the plan (field training) are offered only in summer
    if course.semester == 3 and term != "summer":
        reasons.append("offered only in the summer semester")

    # Optional: course is offered only in its plan term
    elif (STRICT_OFFERING and term != "summer" and course.semester is not None
          and course.semester != TERM_NUMBER[term]):
        reasons.append(f"not offered in the {term} semester")

    return reasons


def check_registration(student, courses, selection, term, is_graduating=False):
    # term: "fall", "spring" or "summer"
    selection = set(selection)
    res = RegistrationResult()
    res.max_credits = max_credit_hours(student.gpa)
    earned = student.earned_credits(courses)

    # Article 28: dismissed students cannot register
    if student.warnings >= DISMISSAL_TOTAL_WARNINGS:
        res.plan_errors.append(f"student has {student.warnings} warnings (dismissal limit is {DISMISSAL_TOTAL_WARNINGS})")

    if not selection:
        res.plan_errors.append("no courses selected")

    # Per-course checks
    known = set()
    for code in sorted(selection):
        if code not in courses:
            res.course_errors[code] = ["unknown course code"]
            continue
        known.add(code)
        reasons = check_course(student, courses[code], term, earned)
        if reasons:
            res.course_errors[code] = reasons

    res.total_credits = sum(courses[c].credits for c in known)

    # Maximum load by GPA (Table 2); the last semester may exceed it with Faculty Council approval
    if res.total_credits > res.max_credits:
        if is_graduating:
            res.notes.append(f"{res.total_credits} credits exceed the {res.max_credits}-credit limit: "
                             "needs Faculty Council approval (graduation semester)")
        else:
            res.plan_errors.append(f"{res.total_credits} credits exceed the maximum of "
                                   f"{res.max_credits} for GPA {student.gpa}")

    # Minimum load (only when the number is known)
    if MIN_HOURS is not None and res.total_credits < MIN_HOURS and not is_graduating:
        res.plan_errors.append(f"{res.total_credits} credits are below the minimum of {MIN_HOURS}")

    # Summer: limited number of courses
    if term == "summer":
        limit = SUMMER_MAX_COURSES_GRADUATING if is_graduating else SUMMER_MAX_COURSES
        if len(known) > limit:
            res.plan_errors.append(f"{len(known)} courses selected, summer limit is {limit}")

    # Elective slots: passed + newly selected electives of a kind cannot exceed the plan's slots
    for kind, limit in SLOT_LIMITS.items():
        done = sum(1 for c in student.passed if c in courses and courses[c].kind == kind)
        new = sum(1 for c in known if courses[c].kind == kind and c not in student.passed)
        if done + new > limit:
            res.plan_errors.append(f"too many '{kind}' courses: {done} passed + {new} selected, "
                                   f"but the plan has {limit} slot(s)")

    # Article 26: at most 5 improvement courses (not enforced for warning/graduation cases).
    # Improvements used in earlier semesters are not tracked yet.
    improving = [c for c in known if c in student.passed]
    exempt = student.gpa < 2.0 or student.warnings > 0
    if len(improving) > MAX_IMPROVEMENT_COURSES and not exempt:
        res.plan_errors.append(f"{len(improving)} improvement courses, the limit is {MAX_IMPROVEMENT_COURSES}")

    return res


def print_result(res):
    print("VALID ✓" if res.valid else "NOT VALID ✗")
    print(f"Credits: {res.total_credits} / max {res.max_credits}")
    for code, reasons in res.course_errors.items():
        for r in reasons:
            print(f"  [{code}] {r}")
    for e in res.plan_errors:
        print(f"  [plan] {e}")
    for n in res.notes:
        print(f"  [note] {n}")
