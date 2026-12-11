"""Tests for graduation-plan JSON and CSV exports."""
import csv
import io
import json
import unittest

from rules import Course, Student
from exporters import export_plan_csv, export_plan_json


class PlanExportTests(unittest.TestCase):
    def setUp(self):
        self.courses = {
            "CS101": Course(
                code="CS101",
                name="مقدمة في الحاسب",
                credits=3,
                prereqs=frozenset(),
                level=1,
                semester=1,
                kind="required",
            )
        }
        self.student = Student(
            student_id=123,
            name="Test Student",
            gpa=2.5,
            passed=set(),
            failed=set(),
            improve=set(),
        )
        self.result = {
            "status": "ok",
            "message": "Plan generated",
            "replans": 0,
            "steps": [
                {"term": "fall", "courses": ["CS101"], "credits": 3}
            ],
            "simulation": {
                "rows": [{
                    "term_no": 1,
                    "term": "fall",
                    "credits": 3,
                    "max_load": 18,
                    "gpa": 2.7,
                    "warned": False,
                    "warnings": 0,
                }],
                "final_gpa": 2.7,
                "warnings": 0,
                "graduates": True,
            },
        }

    def test_json_contains_student_plan_and_course(self):
        exported = json.loads(
            export_plan_json(self.student, self.result, self.courses)
        )
        self.assertEqual(exported["student"]["name"], "Test Student")
        self.assertEqual(exported["plan"]["estimated_final_gpa"], 2.7)
        self.assertEqual(exported["terms"][0]["courses"][0]["code"], "CS101")
        self.assertEqual(
            exported["terms"][0]["courses"][0]["name"],
            "مقدمة في الحاسب",
        )

    def test_csv_has_one_row_per_course(self):
        exported = export_plan_csv(self.student, self.result, self.courses)
        rows = list(csv.DictReader(io.StringIO(exported)))
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["course_code"], "CS101")
        self.assertEqual(rows[0]["term"], "fall")
        self.assertEqual(rows[0]["course_credits"], "3")

    def test_export_without_plan_fails_clearly(self):
        with self.assertRaises(ValueError):
            export_plan_json(self.student, {"steps": []}, self.courses)


if __name__ == "__main__":
    unittest.main()
