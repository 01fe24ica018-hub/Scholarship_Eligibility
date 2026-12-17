"""Batch tests TC051-TC075 for Scholarship Eligibility Check Register.

Place this file in the project root (beside app.py) and run:
    python run_engine3_tests.py

Each test uses its own temporary working directory and scholarship.db.
The project's real scholarship.db is not opened or modified.
"""

from __future__ import annotations

import html
import os
import re
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path
from werkzeug.security import generate_password_hash

PROJECT_DIR = Path(__file__).resolve().parent
if str(PROJECT_DIR) not in sys.path:
    sys.path.insert(0, str(PROJECT_DIR))

try:
    import app as project
except Exception as exc:
    print("Could not import the Flask project.")
    print("Place this file beside app.py and activate your project's venv.")
    print(f"Import error: {exc}")
    raise SystemExit(2)

project.app.config.update(TESTING=True)


class Engine3BatchTests(unittest.TestCase):
    """One isolated temporary database per test case."""

    PASSWORD = "Engine3Test@123"
    ADMIN_EMAIL = "engine3-test-admin@example.com"
    ADMIN_PASSWORD = "Engine3TestAdmin@123"

    def setUp(self):
        self.original_cwd = os.getcwd()
        self.temp_dir = tempfile.TemporaryDirectory(prefix="scholarship_engine3_")
        os.chdir(self.temp_dir.name)
        project.initialize_database()

        # Configure a temporary test-only admin account inside this process.
        # This does not change the user's environment variables or real database.
        project.ADMIN_EMAIL = self.ADMIN_EMAIL
        project.ADMIN_PASSWORD_HASH = generate_password_hash(self.ADMIN_PASSWORD)

        self.client = project.app.test_client()
        login_response = self.client.post(
            "/admin/login",
            data={"email": self.ADMIN_EMAIL, "password": self.ADMIN_PASSWORD},
            follow_redirects=False,
        )
        if login_response.status_code != 302:
            raise RuntimeError(
                "Test setup could not log in to the admin test account. "
                f"Admin login returned HTTP {login_response.status_code}."
            )

    def tearDown(self):
        os.chdir(self.original_cwd)
        self.temp_dir.cleanup()

    def _connect(self):
        return sqlite3.connect("scholarship.db")

    def _insert_student(
        self,
        name="Engine3 Student",
        email=None,
        percentage=75.0,
        income=150000.0,
        eligibility=None,
    ):
        if email is None:
            email = f"{name.lower().replace(' ', '.')}.{self._next_id()}@example.com"
        conn = self._connect()
        try:
            cursor = conn.execute(
                """INSERT INTO students
                   (name, email, phone, password, percentage, annual_income, eligibility)
                   VALUES (?, ?, ?, ?, ?, ?, ?)""",
                (name, email, "9876543210", "test-password", percentage, income, eligibility),
            )
            conn.commit()
            return cursor.lastrowid
        finally:
            conn.close()

    def _next_id(self):
        conn = self._connect()
        try:
            return conn.execute("SELECT COUNT(*) FROM students").fetchone()[0] + 1
        finally:
            conn.close()

    def _rows(self):
        conn = self._connect()
        try:
            return conn.execute(
                "SELECT id, name, email, percentage, annual_income, eligibility FROM students ORDER BY id"
            ).fetchall()
        finally:
            conn.close()

    def _plain_admin_page(self):
        response = self.client.get("/admin/dashboard")
        self.assertEqual(response.status_code, 200)
        raw = response.get_data(as_text=True)
        plain = html.unescape(re.sub(r"<[^>]*>", " ", raw))
        return re.sub(r"\s+", " ", plain).strip(), raw

    def _assert_metric(self, plain_text, labels, value):
        if isinstance(labels, str):
            labels = [labels]
        count = re.escape(str(value))
        for label in labels:
            label_pattern = re.escape(label)
            # The template may place the number either immediately before or after its label.
            pattern = rf"(?:{label_pattern}.{{0,45}}\b{count}\b|\b{count}\b.{{0,45}}{label_pattern})"
            if re.search(pattern, plain_text, flags=re.IGNORECASE):
                return
        self.fail(f"Could not find metric {labels!r} with value {value!r} in: {plain_text[:500]}")

    def _evaluate(self):
        project.evaluate_eligibility()

    # TC051
    def test_TC051_admin_dashboard_opens(self):
        self._insert_student()
        response = self.client.get("/admin/dashboard")
        self.assertEqual(response.status_code, 200)

    # TC052
    def test_TC052_total_student_count_is_displayed(self):
        for n in range(3):
            self._insert_student(name=f"Total Count Student {n}")
        plain, _ = self._plain_admin_page()
        self._assert_metric(plain, ["Total Students", "Total students"], 3)

    # TC053
    def test_TC053_eligible_count_is_displayed(self):
        self._insert_student(name="Eligible One", eligibility="Eligible")
        self._insert_student(name="Eligible Two", eligibility="Eligible")
        self._insert_student(name="Not Eligible One", eligibility="Not Eligible")
        plain, _ = self._plain_admin_page()
        self._assert_metric(plain, ["Eligible Students", "Eligible"], 2)

    # TC054
    def test_TC054_not_eligible_count_is_displayed(self):
        self._insert_student(name="Not Eligible One", eligibility="Not Eligible")
        self._insert_student(name="Not Eligible Two", eligibility="Not Eligible")
        self._insert_student(name="Eligible One", eligibility="Eligible")
        plain, _ = self._plain_admin_page()
        self._assert_metric(plain, ["Not Eligible Students", "Not Eligible"], 2)

    # TC055
    def test_TC055_incomplete_count_is_displayed(self):
        self._insert_student(name="Incomplete One", percentage=None, income=100000,
                             eligibility="Incomplete Information")
        self._insert_student(name="Eligible One", eligibility="Eligible")
        plain, _ = self._plain_admin_page()
        self._assert_metric(plain, ["Incomplete Information", "Incomplete"], 1)

    # TC056
    def test_TC056_student_name_is_shown_in_records(self):
        self._insert_student(name="Dashboard Record Student")
        plain, _ = self._plain_admin_page()
        self.assertIn("Dashboard Record Student", plain)

    # TC057
    def test_TC057_student_email_is_shown_in_records(self):
        email = "record.email@example.com"
        self._insert_student(name="Email Record Student", email=email)
        plain, _ = self._plain_admin_page()
        self.assertIn(email, plain)

    # TC058
    def test_TC058_student_percentage_is_shown_in_records(self):
        self._insert_student(name="Percentage Record Student", percentage=87.5)
        plain, _ = self._plain_admin_page()
        self.assertIn("87.5", plain)

    # TC059
    def test_TC059_student_income_is_shown_in_records(self):
        self._insert_student(name="Income Record Student", income=123456)
        plain, _ = self._plain_admin_page()
        self.assertIn("123456", plain)

    # TC060
    def test_TC060_evaluate_button_posts_to_evaluation_route(self):
        self._insert_student()
        _, raw = self._plain_admin_page()
        self.assertRegex(raw.lower(), r'<form[^>]*action=["\']/admin/evaluate["\']')
        self.assertRegex(raw.lower(), r'<form[^>]*method=["\']post["\']')

    # TC061
    def test_TC061_evaluate_route_redirects_to_admin_dashboard(self):
        self._insert_student()
        response = self.client.post("/admin/evaluate", follow_redirects=False)
        self.assertEqual(response.status_code, 302)
        self.assertIn("/admin/dashboard", response.headers.get("Location", ""))

    # TC062
    def test_TC062_percentage_and_income_within_limits_are_eligible(self):
        student_id = self._insert_student(percentage=60, income=250000)
        self._evaluate()
        row = next(row for row in self._rows() if row[0] == student_id)
        self.assertEqual(row[5], "Eligible")

    # TC063
    def test_TC063_percentage_below_minimum_is_not_eligible(self):
        student_id = self._insert_student(percentage=59.99, income=100000)
        self._evaluate()
        row = next(row for row in self._rows() if row[0] == student_id)
        self.assertEqual(row[5], "Not Eligible")

    # TC064
    def test_TC064_income_above_limit_is_not_eligible(self):
        student_id = self._insert_student(percentage=80, income=250000.01)
        self._evaluate()
        row = next(row for row in self._rows() if row[0] == student_id)
        self.assertEqual(row[5], "Not Eligible")

    # TC065
    def test_TC065_percentage_exactly_sixty_is_eligible(self):
        student_id = self._insert_student(percentage=60, income=200000)
        self._evaluate()
        row = next(row for row in self._rows() if row[0] == student_id)
        self.assertEqual(row[5], "Eligible")

    # TC066
    def test_TC066_income_exactly_two_hundred_fifty_thousand_is_eligible(self):
        student_id = self._insert_student(percentage=75, income=250000)
        self._evaluate()
        row = next(row for row in self._rows() if row[0] == student_id)
        self.assertEqual(row[5], "Eligible")

    # TC067
    def test_TC067_income_above_limit_by_one_is_not_eligible(self):
        student_id = self._insert_student(percentage=75, income=250001)
        self._evaluate()
        row = next(row for row in self._rows() if row[0] == student_id)
        self.assertEqual(row[5], "Not Eligible")

    # TC068
    def test_TC068_low_percentage_and_high_income_are_not_eligible(self):
        student_id = self._insert_student(percentage=50, income=300000)
        self._evaluate()
        row = next(row for row in self._rows() if row[0] == student_id)
        self.assertEqual(row[5], "Not Eligible")

    # TC069
    def test_TC069_missing_percentage_is_incomplete(self):
        student_id = self._insert_student(percentage=None, income=100000)
        self._evaluate()
        row = next(row for row in self._rows() if row[0] == student_id)
        self.assertEqual(row[5], "Incomplete Information")

    # TC070
    def test_TC070_missing_income_is_incomplete(self):
        student_id = self._insert_student(percentage=80, income=None)
        self._evaluate()
        row = next(row for row in self._rows() if row[0] == student_id)
        self.assertEqual(row[5], "Incomplete Information")

    # TC071
    def test_TC071_both_academic_values_missing_are_incomplete(self):
        student_id = self._insert_student(percentage=None, income=None)
        self._evaluate()
        row = next(row for row in self._rows() if row[0] == student_id)
        self.assertEqual(row[5], "Incomplete Information")

    # TC072
    def test_TC072_multiple_students_are_evaluated_in_one_run(self):
        self._insert_student(name="Batch Eligible", percentage=80, income=100000)
        self._insert_student(name="Batch Not Eligible", percentage=40, income=100000)
        self._insert_student(name="Batch Incomplete", percentage=None, income=100000)
        self._evaluate()
        statuses = [row[5] for row in self._rows()]
        self.assertEqual(statuses, ["Eligible", "Not Eligible", "Incomplete Information"])

    # TC073
    def test_TC073_evaluation_updates_database_records(self):
        student_id = self._insert_student(percentage=90, income=100000, eligibility=None)
        self._evaluate()
        row = next(row for row in self._rows() if row[0] == student_id)
        self.assertEqual(row[5], "Eligible")

    # TC074
    def test_TC074_repeated_evaluation_keeps_same_result(self):
        student_id = self._insert_student(percentage=70, income=180000)
        self._evaluate()
        first = next(row[5] for row in self._rows() if row[0] == student_id)
        self._evaluate()
        second = next(row[5] for row in self._rows() if row[0] == student_id)
        self.assertEqual(first, "Eligible")
        self.assertEqual(second, first)

    # TC075
    def test_TC075_admin_dashboard_rejects_unauthenticated_access(self):
        # Use a separate client with no admin session.
        self._insert_student()
        anonymous_client = project.app.test_client()
        response = anonymous_client.get("/admin/dashboard", follow_redirects=False)
        self.assertEqual(response.status_code, 302)
        self.assertIn("/admin/login", response.headers.get("Location", ""))


class CaseIdTextResult(unittest.TextTestResult):
    def _case_id(self, test):
        method = getattr(test, "_testMethodName", "")
        match = re.match(r"test_(TC\d+)", method)
        return match.group(1) if match else method

    def addSuccess(self, test):
        super().addSuccess(test)
        print(f"PASS  {self._case_id(test)}")

    def addFailure(self, test, err):
        super().addFailure(test, err)
        print(f"FAIL  {self._case_id(test)}")

    def addError(self, test, err):
        super().addError(test, err)
        print(f"ERROR {self._case_id(test)}")

    def addSkip(self, test, reason):
        super().addSkip(test, reason)
        print(f"SKIP  {self._case_id(test)}: {reason}")


class CaseIdTextRunner(unittest.TextTestRunner):
    resultclass = CaseIdTextResult


def main():
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(Engine3BatchTests)
    result = CaseIdTextRunner(verbosity=0).run(suite)
    passed = result.testsRun - len(result.failures) - len(result.errors) - len(result.skipped)
    print("-" * 70)
    print("ENGINE 3 BATCH SUMMARY (TC051-TC075)")
    print(f"Passed: {passed}")
    print(f"Failed: {len(result.failures)}")
    print(f"Errors: {len(result.errors)}")
    print(f"Skipped: {len(result.skipped)}")
    print("Note: Tests use a temporary scholarship.db; your real database is not changed.")
    print("Security check: TC075 verifies that unauthenticated dashboard access redirects to /admin/login.")
    if not result.wasSuccessful():
        raise SystemExit(1)


if __name__ == "__main__":
    main()
