"""
exporters.py - export a generated graduation plan as JSON or CSV.
"""
import csv
import io
import json

from planner import selection_reason, term_states


def _plan_data(student, result, courses):
    """Build a serializable representation of the generated graduation plan."""
    if not result or not result.get("steps"):
        raise ValueError("Build a graduation plan before exporting it.")

    rows = result.get("simulation", {}).get("rows", [])
    if len(rows) != len(result["steps"]):
        raise ValueError("The plan and simulation data do not match.")

    states = term_states(student, result)
    terms = []

    for index, (step, simulation_row, state) in enumerate(
        zip(result["steps"], rows, states), start=1
    ):
        planned_courses = []
        for code in step["courses"]:
            course = courses[code]
            planned_courses.append({
                "code": code,
                "name": course.name,
                "credits": course.credits,
                "selection_reason": selection_reason(state, courses, code),
            })

        terms.append({
            "term_number": index,
            "term": step["term"],
            "credits": step["credits"],
            "cumulative_gpa": simulation_row["gpa"],
            "maximum_load": simulation_row["max_load"],
            "academic_warning": simulation_row["warned"],
            "courses": planned_courses,
        })

    simulation = result.get("simulation", {})
    return {
        "student": {
            "id": student.student_id,
            "name": student.name,
            "current_gpa": student.gpa,
            "current_warnings": student.warnings,
        },
        "plan": {
            "status": result.get("status"),
            "message": result.get("message", ""),
            "replans": result.get("replans", 0),
            "total_terms": len(terms),
            "estimated_final_gpa": simulation.get("final_gpa"),
            "total_warnings": simulation.get("warnings"),
            "graduates": simulation.get("graduates"),
        },
        "terms": terms,
    }


def export_plan_json(student, result, courses):
    """Return the complete graduation plan as a UTF-8-friendly JSON string."""
    return json.dumps(
        _plan_data(student, result, courses),
        ensure_ascii=False,
        indent=2,
    )


def export_plan_csv(student, result, courses):
    """Return one CSV row per planned course, including its term summary."""
    data = _plan_data(student, result, courses)
    output = io.StringIO(newline="")
    fieldnames = [
        "term_number", "term", "term_credits", "maximum_load",
        "cumulative_gpa", "academic_warning", "course_code",
        "course_name", "course_credits", "selection_reason",
    ]
    writer = csv.DictWriter(output, fieldnames=fieldnames)
    writer.writeheader()

    for term in data["terms"]:
        for course in term["courses"]:
            writer.writerow({
                "term_number": term["term_number"],
                "term": term["term"],
                "term_credits": term["credits"],
                "maximum_load": term["maximum_load"],
                "cumulative_gpa": term["cumulative_gpa"],
                "academic_warning": term["academic_warning"],
                "course_code": course["code"],
                "course_name": course["name"],
                "course_credits": course["credits"],
                "selection_reason": course["selection_reason"],
            })

    return output.getvalue()
