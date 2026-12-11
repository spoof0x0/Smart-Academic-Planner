"""
app.py - the Streamlit interface. Run with:  streamlit run app.py
"""

import sys
from pathlib import Path

import pandas as pd
import streamlit as st

ROOT = Path(__file__).resolve().parent.parent
ALGORITHMS_DIR = ROOT / "algorithms"

sys.path.insert(0, str(ALGORITHMS_DIR))

import rules
from csp import plan_position
from planner import (
    build_plan, explain_course, load_courses_excel, load_courses_json,
    load_courses_sqlserver, load_student, save_student,
    selection_reason, term_states
)
from exporters import export_plan_csv, export_plan_json
from rules import Student, max_credit_hours, validate_courses



st.set_page_config(page_title="Academic Planner", page_icon="🎓", layout="wide")
st.title("🎓 Academic Planner")
st.caption("Communications and Computer Engineering - credit hours program (156 credits)")

SCENARIOS = {"Optimistic (term GPA 3.3)": "optimistic",
             "Normal (term GPA 2.7)": "normal",
             "Pessimistic (term GPA 2.0)": "pessimistic",
             "Custom": "custom"}


# ---------- Course data ----------
@st.cache_resource(show_spinner="Loading courses...")
def get_courses_excel(path):
    return load_courses_excel(path)


@st.cache_resource(show_spinner="Loading courses...")
def get_courses_json(folder):
    return load_courses_json(folder)


@st.cache_resource(show_spinner="Loading courses...")
def get_courses_sqlserver(server, user, password, database):
    return load_courses_sqlserver(server=server, user=user, password=password, database=database)


with st.sidebar:
    st.header("Database connection (SQL Server)")
    db_server = st.text_input("Server name", r".\SQLEXPRESS", key="db_server")
    db_user = st.text_input("User (empty = Windows login)", "", key="db_user")
    db_password = st.text_input("Password", type="password", key="db_password")
    db_name = st.text_input("Database", "Communications_Computer_Engineering", key="db_name")
    st.header("Course data")
    source = st.radio("Load courses from", ["Excel file", "SQL Server", "JSON files"], key="source")
    excel_path = st.text_input("Excel file", str(ROOT / "data" / "Xlsx" / "CEC_database_data.xlsx"), key="excel_path") if source == "Excel file" else None
    json_folder = st.text_input("JSON folder", str(ROOT / "data" / "Json"), key="json_folder") if source == "JSON files" else None
db_params = dict(server=db_server, user=db_user, password=db_password, database=db_name)

try:
    if source == "Excel file":
        courses = get_courses_excel(excel_path)
    elif source == "JSON files":
        courses = get_courses_json(json_folder)
    else:
        courses = get_courses_sqlserver(db_server, db_user, db_password, db_name)
except Exception as e:
    st.error(f"Could not load the course data: {e}")
    st.stop()

# offerings.json: fall = odd plan semesters, spring = even ones, summer = all courses
rules.STRICT_OFFERING = source == "JSON files"

# course codes differ between sources, so drop old selections and plans when the source changes
if st.session_state.get("last_source", source) != source:
    for k in ("passed", "failed", "improve"):
        st.session_state[k] = [c for c in st.session_state.get(k, []) if c in courses]
    st.session_state.pop("result", None)
st.session_state["last_source"] = source

problems = validate_courses(courses)
if problems:
    st.error("The course data has problems:")
    for p in problems:
        st.write("-", p)
    st.stop()
with st.sidebar:
    st.success(f"{len(courses)} courses loaded")

options = sorted(courses, key=lambda c: (plan_position(courses[c]), c))
label = lambda code: f"{code} - {courses[code].name}"

tab_student, tab_courses, tab_plan, tab_why = st.tabs(
    ["1. Student", "2. Courses", "3. Graduation plan", "4. Why this course?"])

# ---------- Database helpers for the student tab ----------
def load_cb():
    sid = st.session_state.get("sid", "").strip()
    if not sid.isdigit():
        st.session_state["db_msg"] = ("error", "Enter a numeric university ID first")
        return
    try:
        data = load_student(db_params, int(sid))
    except Exception as e:
        st.session_state["db_msg"] = ("error", f"Database error: {e}")
        return
    if data is None:
        st.session_state["db_msg"] = ("info", f"No student with ID {sid} in the database")
        return
    st.session_state.update(name=data["name"], year=data["year"], gpa=data["gpa"], warnings=data["warnings"],
                            passed=sorted(data["passed"]), failed=sorted(data["failed"]),
                            improve=sorted(data["improve"]))
    st.session_state["db_msg"] = ("success", f"Loaded {data['name']} from the database")


# ---------- 1. Student ----------
with tab_student:
    c1, c2 = st.columns(2)
    sid_text = c1.text_input("University ID *", key="sid")
    name = c1.text_input("Student name *", key="name")
    year = c1.selectbox("Academic year", [1, 2, 3, 4, 5], key="year")
    id_ok = sid_text.strip().isdigit() and name.strip() != ""
    gpa = c1.number_input("Current cumulative GPA", 0.0, 4.0, 2.5, 0.01, key="gpa")
    warnings = c1.number_input("Academic warnings so far", 0, 8, 0, key="warnings")
    start_term = c2.selectbox("Next term to register", ["fall", "spring"], key="start_term")

    allow_summer_courses = c2.checkbox(
        "Allow regular courses in summer",
        value=False,
        key="allow_summer_courses"
    )

    scenario_label = c2.selectbox("Expected performance in the coming terms", list(SCENARIOS), index=1, key="scenario")
    scenario = SCENARIOS[scenario_label]
    if scenario == "custom":
        term_gpa = c2.slider("Expected GPA of each coming term", 0.0, 4.0, 2.5, 0.05, key="custom_gpa")
    else:
        term_gpa = scenario
    sem_done = c2.number_input("Main semesters already studied", 0, 20, 2, key="sem_done")
    st.info(f"With GPA {gpa:.2f} the student can register at most {max_credit_hours(gpa)} credits per semester.")
    b1, b2 = st.columns(2)
    b1.button("Load student by ID", on_click=load_cb, key="load_btn")
    if b2.button("Save student to the database", type="primary", key="save_btn"):
        if not id_ok:
            st.session_state["db_msg"] = ("error", "Enter the student name and a numeric university ID first")
        else:
            try:
                save_student(db_params, int(sid_text), name.strip(), int(year), float(gpa), int(warnings),
                             set(st.session_state.get("passed", [])), set(st.session_state.get("failed", [])),
                             set(st.session_state.get("improve", [])))
                st.session_state["db_msg"] = ("success", f"Saved student {sid_text} ({name.strip()}) in the database")
            except Exception as e:
                st.session_state["db_msg"] = ("error", f"Database error: {e}")
    msg = st.session_state.pop("db_msg", None)
    if msg:
        getattr(st, msg[0])(msg[1])

# ---------- 2. Courses ----------
def fill_passed():
    n = st.session_state["fill_upto"]
    st.session_state["passed"] = [c for c in options if courses[c].kind == "required"
                                  and plan_position(courses[c]) <= n]


with tab_courses:
    st.write("Select the courses the student has already finished. Electives and foreign language must be "
             "selected by hand.")
    q1, q2 = st.columns([2, 1])
    q1.number_input("Quick fill: the student finished the required courses of plan semesters 1 to ...",
                    0, 10, 0, key="fill_upto")
    q2.button("Fill passed courses", on_click=fill_passed, key="fill_btn")
    st.multiselect("Passed courses", options, format_func=label, key="passed")
    st.multiselect("Failed courses (they will be retaken first)", options, format_func=label, key="failed")
    st.multiselect("Passed courses the student wants to improve", options, format_func=label, key="improve")
    st.caption("Improvement courses are checked but not scheduled yet: they do not speed up graduation.")
    earned = sum(courses[c].credits for c in st.session_state.get("passed", []))
    m1, m2 = st.columns(2)
    m1.metric("Passed credits", earned)
    m2.metric("Credits still needed (of 156)", max(0, 156 - earned))

# ---------- 3. Plan ----------
with tab_plan:
    clicked = st.button("Build my graduation plan", type="primary", key="build")
    if clicked and not id_ok:
        st.error("Enter the student name and a numeric university ID in the Student tab first.")
    elif clicked:
        student = Student(int(sid_text), name, float(gpa), int(warnings),
                          set(st.session_state.get("passed", [])),
                          set(st.session_state.get("failed", [])),
                          set(st.session_state.get("improve", [])))
        with st.spinner("Planning the terms... this can take a few seconds"):
            result = build_plan(
                student,
                courses,
                start_term,
                term_gpa,
                int(sem_done),
                allow_summer_courses=allow_summer_courses
            )
        st.session_state["result"] = result
        st.session_state["student_used"] = student

    result = st.session_state.get("result")
    student = st.session_state.get("student_used")
    if result is None:
        st.info("Fill the first two tabs, then press the button.")
    else:
        status = result["status"]
        {"ok": st.success, "gpa_below_2": st.warning, "already_done": st.info}.get(status, st.error)(result["message"])
        for e in result.get("errors", []):
            st.write("-", e)

        if result["steps"]:
            rows = result["simulation"]["rows"]
            sim = result["simulation"]
            k1, k2, k3, k4 = st.columns(4)
            k1.metric("Terms to graduate", len(result["steps"]))
            k2.metric("Estimated final GPA", f"{sim['final_gpa']:.2f}")
            k3.metric("Expected warnings (total)", sim["warnings"])
            k4.metric("Plan rebuilt after GPA drop", result["replans"])

            stats = result["search_stats"]

            s1, s2, s3 = st.columns(3)

            s1.metric("States Expanded", stats["expanded"])
            s2.metric("States Generated", stats["generated"])
            s3.metric(
                "Search Limit Reached",
                "Yes" if stats["limit_reached"] else "No"
            )

            df = pd.DataFrame([{"Term": r["term_no"], "Type": r["term"].capitalize(), "Credits": r["credits"],
                                "Max load": r["max_load"], "Cumulative GPA": r["gpa"],
                                "Warning": "yes" if r["warned"] else ""} for r in rows])
            st.dataframe(df, hide_index=True)
            chart = df.set_index("Term")[["Cumulative GPA"]].copy()
            chart["Minimum 2.00"] = 2.0
            st.line_chart(chart)

            states = term_states(student, result)
            for i, (step, state) in enumerate(zip(result["steps"], states), 1):
                r = rows[i - 1]
                title = (f"Term {i} - {step['term'].capitalize()} - {step['credits']} credits - "
                         f"GPA {r['gpa']:.2f}" + ("  (academic warning)" if r["warned"] else ""))
                with st.expander(title, expanded=(i == 1)):
                    st.dataframe(pd.DataFrame([{
                        "Code": c, "Course": courses[c].name, "Credits": courses[c].credits,
                        "Why it was chosen": selection_reason(state, courses, c)} for c in step["courses"]]),
                        hide_index=True)
            st.caption("The GPA values are estimates based on the performance you selected, not a final result.")
            st.subheader("Export graduation plan")
            export_json = export_plan_json(student, result, courses)
            export_csv = export_plan_csv(student, result, courses)

            download_json, download_csv = st.columns(2)
            download_json.download_button(
                "Download JSON",
                data=export_json,
                file_name=f"graduation_plan_{student.student_id}.json",
                mime="application/json",
                key="download_plan_json",
            )
            download_csv.download_button(
                "Download CSV",
                data=export_csv,
                file_name=f"graduation_plan_{student.student_id}.csv",
                mime="text/csv",
                key="download_plan_csv",
            )


# ---------- 4. Why ----------
with tab_why:
    result = st.session_state.get("result")
    student = st.session_state.get("student_used")
    if not result or not result["steps"]:
        st.info("Build a plan first.")
    else:
        w1, w2 = st.columns(2)
        term_no = w1.number_input("Term", 1, len(result["steps"]), 1, key="why_term")
        code = w2.selectbox("Course", options, format_func=label, key="why_course")
        verdict, reasons = explain_course(student, result, courses, int(term_no), code)
        step = result["steps"][int(term_no) - 1]
        if verdict == "selected":
            st.success(f"{code} is registered in term {int(term_no)} ({step['term']}).")
        else:
            st.warning(f"{code} is NOT registered in term {int(term_no)} ({step['term']}).")
        for r in reasons:
            st.write("-", r)
