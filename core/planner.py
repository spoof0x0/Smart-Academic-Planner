"""
planner.py - connects everything: course loaders (Excel / SQL Server / JSON), the full planning pipeline
(phase 7), explanations (phase 8) and saving / loading students.
"""
from dataclasses import replace

from astar import is_goal, plan_graduation
from gpa import simulate_plan
from rules import (DISMISSAL_TOTAL_WARNINGS, SLOT_LIMITS, Course, check_course, max_credit_hours,
                   validate_student)


# ---------- Loaders ----------
def _connect(server, database, user="", password=""):
    # Empty user = Windows authentication (the same login SSMS uses)
    import pyodbc
    installed = pyodbc.drivers()
    wanted = ["ODBC Driver 18 for SQL Server", "ODBC Driver 17 for SQL Server", "SQL Server"]
    driver = next((d for d in wanted if d in installed), None)
    if driver is None:
        raise RuntimeError("No SQL Server ODBC driver is installed")
    text = f"DRIVER={{{driver}}};SERVER={server};DATABASE={database};"
    text += f"UID={user};PWD={password};" if user else "Trusted_Connection=yes;"
    if driver != "SQL Server":
        text += "TrustServerCertificate=yes;"
    return pyodbc.connect(text)


def _fetch_dicts(cur, sql, *args):
    cur.execute(sql, args) if args else cur.execute(sql)
    names = [d[0] for d in cur.description]
    return [dict(zip(names, row)) for row in cur.fetchall()]


def load_courses_sqlserver(**conn_params):
    conn = _connect(**conn_params)
    try:
        cur = conn.cursor()
        rows = _fetch_dicts(cur, "SELECT * FROM Courses")
        links = _fetch_dicts(cur, "SELECT course_id, prerequisite_id FROM Prerequisites")
    finally:
        conn.close()
    return _build_courses(rows, [(r["course_id"], r["prerequisite_id"]) for r in links])


def load_courses_excel(path):
    import pandas as pd
    cdf = pd.read_excel(path, sheet_name="Courses")
    pdf = pd.read_excel(path, sheet_name="Prerequisites")
    cdf = cdf.astype(object).where(cdf.notna(), None)
    rows = cdf.to_dict("records")
    return _build_courses(rows, list(zip(pdf["course_id"], pdf["prerequisite_id"])))


def load_courses_json(folder):
    # Reads courses.json and prerequisites.json from a folder
    import json
    import os

    def read(name):
        with open(os.path.join(folder, name), encoding="utf-8-sig") as f:
            return json.load(f)

    data = read("courses.json")
    min_credits = {"ELE201": 60, "ELE301": 90, "ELE401": 110}   # the "After N credit hours" notes
    courses = {}

    def add(item, kind, level=None, semester=None):
        courses[item["code"]] = dict(code=item["code"], name=item["name"], credits=int(item["credit_hours"]),
                                     level=level, semester=semester, kind=kind,
                                     min_credits=min_credits.get(item["code"], 0))

    for c in data["fixed_courses"]:
        n = c["semester"]                                       # plan semester 1..10
        if c["code"] == "GEN080":                               # the foreign language slot
            add(c, "elective_foreign_lang")
        elif c["category"] == "summer":
            add(c, "required", (n + 1) // 2, 3)
        else:
            add(c, "required", (n + 1) // 2, 1 if n % 2 else 2)
    for key, kind in (("university_electives", "elective_univ"),
                      ("specialized_electives_list_1", "elective_list1"),
                      ("specialized_electives_list_2", "elective_list2")):
        for c in data[key]:
            add(c, kind)

    # prerequisites.json uses two directions:
    #   required course   -> the courses it opens
    #   specialized elective -> the courses it needs
    prereqs = {code: set() for code in courses}
    for code, others in read("prerequisites.json")["prerequisites"].items():
        for other in others:
            if courses[code]["kind"] in ("elective_list1", "elective_list2"):
                prereqs[code].add(other)
            else:
                prereqs[other].add(code)
    return {code: Course(prereqs=frozenset(prereqs[code]), **c) for code, c in courses.items()}


def _build_courses(rows, links):
    code_of = {r["course_id"]: r["course_code"] for r in rows}
    prereqs = {r["course_code"]: set() for r in rows}
    for cid, pid in links:
        prereqs[code_of[cid]].add(code_of[pid])
    toint = lambda v: None if v is None else int(v)
    return {
        r["course_code"]: Course(
            code=r["course_code"], name=r["course_name"], credits=int(r["credit_hours"]),
            prereqs=frozenset(prereqs[r["course_code"]]),
            level=toint(r["academic_level"]), semester=toint(r["semester"]),
            kind=r["course_type"], min_credits=int(r["min_credits_required"] or 0),
        )
        for r in rows
    }


# ======================= Phase 7: integration =======================
def _next_state(main_term, summer_ok, steps):
    # Next main term and summer availability after a list of committed terms
    for step in steps:
        if step["term"] != "summer":
            main_term = "spring" if main_term == "fall" else "fall"
            summer_ok = (step["term"] == "spring")
        else:
            summer_ok = False
    return main_term, summer_ok


def build_plan(
    student,
    courses,
    start_term="spring",
    term_gpa="normal",
    semesters_completed=2,
    max_replans=15,
    allow_summer_courses=False
):
    # Full pipeline: validate the student, plan with A*, simulate the GPA, and replan whenever
    # the GPA drops enough to lower the maximum load.
    # status: ok / gpa_below_2 / dismissed / invalid_student / already_done / no_plan
    result = {"status": None, "message": "", "steps": [], "simulation": None, "replans": 0}
    result["search_stats"] = {
        "expanded": 0,
        "generated": 0,
        "limit_reached": False,
    }
    # 1) Check the student's data (Phase 2)
    errors = validate_student(student, courses)
    if errors:
        result.update(status="invalid_student", message="Fix the student data first", errors=errors)
        return result

    # 2) A dismissed student cannot register (Article 28)
    if student.warnings >= DISMISSAL_TOTAL_WARNINGS:
        result.update(status="dismissed",
                      message=f"The student has {student.warnings} warnings and cannot register")
        return result

    # 3) Nothing left to study
    if is_goal(set(student.passed), courses):
        result.update(status="already_done", message="All required courses and elective slots are completed")
        return result

    # 4) Plan -> simulate -> replan when the maximum load drops
    current = replace(student, passed=set(student.passed), failed=set(student.failed), improve=set())
    main_term, summer_ok = start_term, False
    consecutive, main_done = None, semesters_completed
    committed, status = [], None

    for attempt in range(max_replans):
        plan = plan_graduation(
            current,
            courses,
            main_term,
            summer_available=summer_ok,
            allow_summer_courses=allow_summer_courses
        )
        stats = result["search_stats"]

        stats["expanded"] += plan["expanded"]
        stats["generated"] += plan["generated"]
        stats["limit_reached"] |= plan["limit_reached"]

        if not plan["steps"]:
            status = "no_plan"
            break
        sim = simulate_plan(current, plan, courses, term_gpa, main_done, consecutive)
        rows = sim["rows"]

        # Keep the terms up to (not including) the first one whose load exceeds the new limit
        k = len(rows)
        for idx, row in enumerate(rows):
            if not row["load_ok"]:
                k = idx
                break
        steps = plan["steps"][:k]
        committed += steps

        if sim["dismissed"] and k == len(rows):
            status = "dismissed"
            break
        if k == len(plan["steps"]):
            break                                          # the whole remaining plan is valid

        # Move to the state after the committed terms and plan again from there
        prefix = simulate_plan(current, {"steps": steps}, courses, term_gpa, main_done, consecutive)
        taken = {c for s_ in steps for c in s_["courses"]}
        current = replace(current, gpa=prefix["gpa_exact"], warnings=prefix["warnings"],
                          passed=current.passed | taken, failed=current.failed - taken)
        consecutive, main_done = prefix["consecutive"], prefix["main_done"]
        main_term, summer_ok = _next_state(main_term, summer_ok, steps)
        result["replans"] += 1
    else:
        status = "no_plan"

    # 5) Final report: replay the whole committed plan from the original student
    final = simulate_plan(student, {"steps": committed}, courses, term_gpa, semesters_completed)
    result["steps"], result["simulation"] = committed, final

    if status == "no_plan":
        result.update(status="no_plan", message="No valid graduation plan was found "
                                                "(search limit reached or no valid selection exists)")
    elif final["dismissed"]:
        result.update(status="dismissed", message="Under this scenario the student is dismissed before graduating")
    elif final["graduates"]:
        result.update(status="ok", message=f"Graduation plan found, estimated final GPA {final['final_gpa']:.2f}")
    else:
        result.update(status="gpa_below_2",
                      message=f"All courses are completed but the estimated GPA {final['final_gpa']:.2f} "
                              "is below 2.00: improvement courses are needed (Article 26)")
    return result


def print_full_plan(result, courses):
    print(f"Status: {result['status']}")
    print(result["message"])
    for e in result.get("errors", []):
        print("  -", e)
    if result["steps"]:
        print(f"Replans: {result['replans']}\n")
        rows = result["simulation"]["rows"]
        for step, r in zip(result["steps"], rows):
            flag = "  ! warning" if r["warned"] else ""
            print(f"Term {r['term_no']:2} ({step['term']:6}) {step['credits']:2} cr | GPA {r['gpa']:.2f}{flag}")
            print("   " + ", ".join(step["courses"]))
        print("\n(GPA values are estimates based on the assumed term GPA)")


# ======================= Phase 8: explanations for the UI =======================
KIND_LABEL = {"elective_foreign_lang": "foreign language", "elective_univ": "university elective",
              "elective_list1": "List 1 elective", "elective_list2": "List 2 elective"}


def term_states(student, result):
    # Rebuild the student's state before each planned term
    states, passed, failed = [], set(student.passed), set(student.failed)
    gpa, warnings = student.gpa, student.warnings
    for step, row in zip(result["steps"], result["simulation"]["rows"]):
        states.append(replace(student, gpa=gpa, warnings=warnings, passed=set(passed),
                              failed=failed - passed, improve=set()))
        passed |= set(step["courses"])
        gpa, warnings = row["gpa"], row["warnings"]
    return states


def selection_reason(state, courses, code):
    # Why a course was chosen in a term
    c = courses[code]
    if code in state.failed:
        return "Retake: the student failed it, so it has the highest priority"
    if c.kind == "required":
        if c.semester == 3:
            return "Field training: offered only in the summer semester"
        left = {x.code for x in courses.values() if x.kind == "required" and x.code not in state.passed}
        direct = {x: [y for y in left if x in courses[y].prereqs] for x in left}
        seen, todo = set(), [code]
        while todo:
            for d in direct.get(todo.pop(), []):
                if d not in seen:
                    seen.add(d)
                    todo.append(d)
        if seen:
            return f"Required course; {len(seen)} remaining required course(s) depend on it"
        return "Required course (no other course depends on it)"
    return f"Fills a {KIND_LABEL.get(c.kind, 'elective')} slot; chosen by priority to complete the term load"


def explain_course(student, result, courses, term_no, code):
    # Returns ("selected" | "excluded", [reasons]) for a course in a planned term
    step = result["steps"][term_no - 1]
    state = term_states(student, result)[term_no - 1]
    if code in step["courses"]:
        return "selected", [selection_reason(state, courses, code)]
    reasons = check_course(state, courses[code], step["term"], state.earned_credits(courses))
    kind = courses[code].kind
    if not reasons and kind in SLOT_LIMITS and code not in state.passed:
        used = sum(1 for p in state.passed if p in courses and courses[p].kind == kind)
        if used >= SLOT_LIMITS[kind]:
            reasons.append(f"all {SLOT_LIMITS[kind]} slot(s) of this kind are already filled")
    if not reasons:
        reasons.append(f"eligible, but not chosen: the load limit of {max_credit_hours(state.gpa)} credits "
                       "was reached or other courses had a higher priority")
    return "excluded", reasons


# ======================= Database: save / load students =======================
def ensure_student_schema(cur):
    # Adds the two columns of the student tables if they do not exist yet
    wanted = [("Students", "academic_warnings", "ALTER TABLE Students ADD academic_warnings INT NOT NULL DEFAULT 0"),
              ("Student_Courses", "status", "ALTER TABLE Student_Courses ADD status VARCHAR(10) NOT NULL DEFAULT 'passed'")]
    for table, column, ddl in wanted:
        cur.execute("SELECT COL_LENGTH(?, ?)", (table, column))
        if cur.fetchone()[0] is None:
            cur.execute(ddl)


def save_student(conn_params, university_id, name, year, gpa, warnings, passed, failed, improve):
    # Saves the student (insert or update) and replaces his course list.
    # An improvement course is stored with status 'improve' instead of 'passed'.
    conn = _connect(**conn_params)
    cur = conn.cursor()
    try:
        ensure_student_schema(cur)
        values = (name, year, round(float(gpa), 2), warnings, university_id)
        cur.execute("UPDATE Students SET Student_name=?, academic_year=?, Current_gpa=?, academic_warnings=? "
                    "WHERE University_id=?", values)
        if cur.rowcount == 0:
            cur.execute("INSERT INTO Students (Student_name, academic_year, Current_gpa, academic_warnings, "
                        "University_id) VALUES (?, ?, ?, ?, ?)", values)
        cur.execute("DELETE FROM Student_Courses WHERE student_id=?", (university_id,))
        for status, codes in (("passed", set(passed) - set(improve)), ("failed", set(failed)), ("improve", set(improve))):
            if codes:
                marks = ",".join(["?"] * len(codes))
                cur.execute("INSERT INTO Student_Courses (student_id, course_id, status) "
                            f"SELECT ?, course_id, ? FROM Courses WHERE course_code IN ({marks})",
                            (university_id, status, *sorted(codes)))
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def load_student(conn_params, university_id):
    # Returns a dict with the stored student, or None if the ID does not exist
    conn = _connect(**conn_params)
    try:
        cur = conn.cursor()
        ensure_student_schema(cur)
        conn.commit()
        found = _fetch_dicts(cur, "SELECT * FROM Students WHERE University_id=?", university_id)
        if not found:
            return None
        row = found[0]
        links = _fetch_dicts(cur, "SELECT c.course_code AS code, sc.status AS status FROM Student_Courses sc "
                                  "JOIN Courses c ON c.course_id = sc.course_id WHERE sc.student_id=?", university_id)
    finally:
        conn.close()
    pick = lambda s: {r["code"] for r in links if r["status"] == s}
    return {"name": row["Student_name"], "year": int(row["academic_year"]),
            "gpa": float(row["Current_gpa"] or 0), "warnings": int(row.get("academic_warnings") or 0),
            "passed": pick("passed") | pick("improve"), "failed": pick("failed"), "improve": pick("improve")}
