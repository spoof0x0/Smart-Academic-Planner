"""
gpa.py - phase 6: GPA estimation and academic warnings.
The student does not enter grades, so the GPA of the coming terms is an ASSUMPTION (a scenario).
"""
from rules import DISMISSAL_TOTAL_WARNINGS, max_credit_hours

GRADE_SCENARIOS = {"optimistic": 3.3, "normal": 2.7, "pessimistic": 2.0}
WARNING_GPA = 2.00              # Article 28: warning if the GPA is below 2.00
GRADUATION_GPA = 2.00           # Article 22: minimum cumulative GPA for the degree
DISMISSAL_CONSECUTIVE = 6       # Article 28: 6 consecutive warnings (8 in total is DISMISSAL_TOTAL_WARNINGS)


def simulate_plan(student, plan, courses, term_gpa, semesters_completed=2, consecutive=None):
    # Replays a graduation plan term by term and tracks the cumulative GPA and the warnings.
    # term_gpa: assumed GPA of every future term (a number, or a key of GRADE_SCENARIOS).
    # semesters_completed: main semesters already studied (warnings start after the 2nd semester).
    if isinstance(term_gpa, str):
        term_gpa = GRADE_SCENARIOS[term_gpa]

    gpa = student.gpa
    # Hours in the cumulative GPA: passed courses + current failed attempts (approximation)
    hours = student.earned_credits(courses) + sum(courses[c].credits for c in student.failed if c in courses)
    points = gpa * hours
    warnings = student.warnings
    if consecutive is None:                              # unknown: assume the worst case
        consecutive = warnings if (warnings > 0 and round(gpa, 2) < WARNING_GPA) else 0
    to_retake = set(student.failed)
    main_done = semesters_completed

    rows, dismissed = [], False
    for i, step in enumerate(plan["steps"], 1):
        max_load = max_credit_hours(gpa)                 # Table 2 uses the GPA before the term

        # Article 22: a retaken failed course replaces the old F (the old attempt had 0 points)
        retaken = [c for c in step["courses"] if c in to_retake]
        hours -= sum(courses[c].credits for c in retaken)
        to_retake -= set(retaken)

        points += term_gpa * step["credits"]
        hours += step["credits"]
        gpa = points / hours

        warned = False
        if step["term"] != "summer":                     # summer terms are not part of the warning sequence
            main_done += 1
            if main_done >= 2 and round(gpa, 2) < WARNING_GPA:
                warnings += 1
                consecutive += 1
                warned = True
            elif round(gpa, 2) >= WARNING_GPA:
                consecutive = 0
        if warnings >= DISMISSAL_TOTAL_WARNINGS or consecutive >= DISMISSAL_CONSECUTIVE:
            dismissed = True

        rows.append({"term_no": i, "term": step["term"], "credits": step["credits"],
                     "term_gpa": term_gpa, "gpa": round(gpa, 2), "max_load": max_load,
                     "load_ok": step["credits"] <= max_load,
                     "warned": warned, "warnings": warnings, "dismissed": dismissed})
        if dismissed:
            break

    final_gpa = round(gpa, 2)
    finished = len(rows) == len(plan["steps"]) and not dismissed
    return {"rows": rows, "final_gpa": final_gpa, "warnings": warnings, "dismissed": dismissed,
            "graduates": finished and final_gpa >= GRADUATION_GPA,
            "all_loads_ok": all(r["load_ok"] for r in rows),
            "gpa_exact": gpa, "consecutive": consecutive, "main_done": main_done}


def print_simulation(sim, title=""):
    if title:
        print(title)
    for r in sim["rows"]:
        flags = ""
        if r["warned"]:
            flags += f"  ! academic warning (total {r['warnings']})"
        if not r["load_ok"]:
            flags += f"  ! load {r['credits']} exceeds the limit {r['max_load']} for the GPA before this term"
        if r["dismissed"]:
            flags += "  ! DISMISSED from the program"
        print(f"Term {r['term_no']:2} ({r['term']:6}) {r['credits']:2} cr | term GPA {r['term_gpa']:.2f} | "
              f"cumulative GPA {r['gpa']:.2f} | max load {r['max_load']}{flags}")
    if sim["dismissed"]:
        print("Result: dismissed before graduation")
    elif sim["graduates"]:
        print(f"Result: graduates with GPA {sim['final_gpa']:.2f}")
    else:
        print(f"Result: final GPA {sim['final_gpa']:.2f} is below {GRADUATION_GPA:.2f}, "
              "the student must retake courses to improve it before graduating")
    print("(estimate based on the assumed term GPA, not a final result)")


def compare_scenarios(student, plan, courses, semesters_completed=2):
    for name, value in GRADE_SCENARIOS.items():
        sim = simulate_plan(student, plan, courses, value, semesters_completed)
        status = "dismissed" if sim["dismissed"] else ("graduates" if sim["graduates"] else "GPA < 2.00")
        loads = "loads OK" if sim["all_loads_ok"] else "some loads exceed the limit"
        print(f"{name:12} (term GPA {value:.1f}): final GPA {sim['final_gpa']:.2f}, "
              f"warnings {sim['warnings']}, {status}, {loads}")
