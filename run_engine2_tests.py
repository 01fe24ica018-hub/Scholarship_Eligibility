"""Batch tests TC026-TC050 for Scholarship Eligibility Check Register.

Place this file in the project root (beside app.py) and run:
    python run_engine2_tests.py

Each test gets a temporary working directory and temporary scholarship.db.
The project's real scholarship.db is not opened or modified.
"""

from __future__ import annotations

import os
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parent
if str(PROJECT_DIR) not in sys.path:
    sys.path.insert(0, str(PROJECT_DIR))

try:
    import app as project
    from werkzeug.security import generate_password_hash, check_password_hash
except Exception as exc:  # show a useful setup error before the test suite starts
    print("Could not import the Flask project.")
    print("Make sure this file is beside app.py and your virtual environment is active.")
    print(f"Import error: {exc}")
    raise SystemExit(2)

project.app.config.update(TESTING=True)


class Engine2BatchTests(unittest.TestCase):
    """One isolated temporary database per test case."""

    TEST_EMAIL = "batch.student@example.com"
    TEST_PASSWORD = "BatchTest@123"

    def setUp(self):
        self.original_cwd = os.getcwd()
        self.temp_dir = tempfile.TemporaryDirectory(prefix="scholarship_engine2_")
        os.chdir(self.temp_dir.name)
        project.initialize_database()
        self.client = project.app.test_client()
        self._insert_student()

    def tearDown(self):
        os.chdir(self.original_cwd)
        self.temp_dir.cleanup()

    def _connect(self):
        return sqlite3.connect("scholarship.db")

    def _insert_student(
        self,
        name="Batch Test Student",
        email=TEST_EMAIL,
        phone="9876543210",
        password=TEST_PASSWORD,
        percentage=78.5,
        annual_income=180000,
        eligibility="Eligible",
    ):
        conn = self._connect()
        try:
            conn.execute(
                """INSERT INTO students
                   (name, email, phone, password, percentage, annual_income, eligibility)
                   VALUES (?, ?, ?, ?, ?, ?, ?)""",
                (
                    name,
                    email,
                    phone,
                    generate_password_hash(password),
                    percentage,
                    annual_income,
                    eligibility,
                ),
            )
            conn.commit()
        finally:
            conn.close()

    def _login(self, email=None, password=None):
        return self.client.post(
            "/login",
            data={
                "email": self.TEST_EMAIL if email is None else email,
                "password": self.TEST_PASSWORD if password is None else password,
            },
            follow_redirects=False,
        )

    def _dashboard(self):
        self._login()
        return self.client.get("/student/dashboard")

    def _student_row(self, email=TEST_EMAIL):
        conn = self._connect()
        try:
            return conn.execute(
                "SELECT id, name, email, phone, password, percentage, annual_income, eligibility "
                "FROM students WHERE email = ?",
                (email,),
            ).fetchone()
        finally:
            conn.close()

    # TC026
    def test_TC026_login_page_opens(self):
        response = self.client.get("/login")
        page = response.get_data(as_text=True).lower()
        self.assertEqual(response.status_code, 200)
        self.assertIn('name="email"', page)
        self.assertIn('name="password"', page)

    # TC027
    def test_TC027_valid_login_opens_student_dashboard(self):
        response = self._login()
        self.assertEqual(response.status_code, 302)
        self.assertIn("/student/dashboard", response.headers.get("Location", ""))
        dashboard = self.client.get("/student/dashboard")
        self.assertEqual(dashboard.status_code, 200)
        self.assertIn("Batch Test Student", dashboard.get_data(as_text=True))

    # TC028
    def test_TC028_incorrect_password_is_rejected(self):
        response = self._login(password="WrongPassword@123")
        self.assertEqual(response.status_code, 302)
        self.assertIn("/login", response.headers.get("Location", ""))
        with self.client.session_transaction() as session:
            self.assertNotIn("student_id", session)

    # TC029
    def test_TC029_unknown_email_is_rejected(self):
        response = self._login(email="not.registered@example.com")
        self.assertEqual(response.status_code, 302)
        self.assertIn("/login", response.headers.get("Location", ""))
        with self.client.session_transaction() as session:
            self.assertNotIn("student_id", session)

    # TC030
    def test_TC030_login_form_marks_both_fields_required(self):
        page = self.client.get("/login").get_data(as_text=True).lower()
        self.assertIn('name="email"', page)
        self.assertIn('name="password"', page)
        self.assertGreaterEqual(page.count("required"), 2)

    # TC031
    def test_TC031_blank_email_is_rejected(self):
        response = self._login(email="")
        self.assertEqual(response.status_code, 302)
        with self.client.session_transaction() as session:
            self.assertNotIn("student_id", session)

    # TC032
    def test_TC032_blank_password_is_rejected(self):
        response = self._login(password="")
        self.assertEqual(response.status_code, 302)
        with self.client.session_transaction() as session:
            self.assertNotIn("student_id", session)

    # TC033
    def test_TC033_registered_password_is_stored_as_hash(self):
        # Exercise the real registration route, not just a database fixture.
        email = "new.registration@example.com"
        response = self.client.post(
            "/register",
            data={
                "name": "New Registration",
                "email": email,
                "phone": "9123456780",
                "password": "SecurePass@123",
            },
            follow_redirects=False,
        )
        self.assertEqual(response.status_code, 302)
        row = self._student_row(email)
        self.assertIsNotNone(row)
        stored = row[4]
        self.assertNotEqual(stored, "SecurePass@123")
        self.assertTrue(check_password_hash(stored, "SecurePass@123"))

    # TC034
    def test_TC034_dashboard_without_login_redirects_to_login(self):
        response = self.client.get("/student/dashboard")
        self.assertEqual(response.status_code, 302)
        self.assertIn("/login", response.headers.get("Location", ""))

    # TC035
    def test_TC035_student_name_is_displayed(self):
        page = self._dashboard().get_data(as_text=True)
        self.assertIn("Batch Test Student", page)

    # TC036
    def test_TC036_student_email_is_displayed(self):
        page = self._dashboard().get_data(as_text=True)
        self.assertIn(self.TEST_EMAIL, page)

    # TC037
    def test_TC037_student_phone_is_displayed(self):
        page = self._dashboard().get_data(as_text=True)
        self.assertIn("9876543210", page)

    # TC038
    def test_TC038_student_percentage_is_displayed(self):
        page = self._dashboard().get_data(as_text=True)
        self.assertIn("78.5", page)

    # TC039
    def test_TC039_annual_income_is_displayed(self):
        page = self._dashboard().get_data(as_text=True)
        self.assertIn("180000", page)

    # TC040
    def test_TC040_pending_status_is_displayed_for_unevaluated_student(self):
        self._insert_student(
            name="Pending Student",
            email="pending.student@example.com",
            phone="9000000001",
            percentage=None,
            annual_income=None,
            eligibility=None,
        )
        self._login()
        self.client.post(
            "/login",
            data={"email": "pending.student@example.com", "password": self.TEST_PASSWORD},
        )
        page = self.client.get("/student/dashboard").get_data(as_text=True).lower()
        self.assertTrue("pending" in page or "incomplete" in page or "not evaluated" in page)

    # TC041
    def test_TC041_eligible_status_is_displayed(self):
        page = self._dashboard().get_data(as_text=True)
        self.assertIn("Eligible", page)

    # TC042
    def test_TC042_not_eligible_status_is_displayed(self):
        self._insert_student(
            name="Not Eligible Student",
            email="not.eligible@example.com",
            phone="9000000002",
            percentage=45,
            annual_income=400000,
            eligibility="Not Eligible",
        )
        self.client.post(
            "/login",
            data={"email": "not.eligible@example.com", "password": self.TEST_PASSWORD},
        )
        page = self.client.get("/student/dashboard").get_data(as_text=True)
        self.assertIn("Not Eligible", page)

    # TC043
    def test_TC043_valid_academic_details_are_saved(self):
        self._login()
        response = self.client.post(
            "/student/academic-details",
            data={"percentage": "82", "annual_income": "150000"},
        )
        self.assertEqual(response.status_code, 302)
        row = self._student_row()
        self.assertEqual(row[5], 82.0)
        self.assertEqual(row[6], 150000.0)

    # TC044
    def test_TC044_percentage_zero_is_accepted(self):
        self._login()
        response = self.client.post(
            "/student/academic-details",
            data={"percentage": "0", "annual_income": "100000"},
        )
        self.assertEqual(response.status_code, 302)
        self.assertEqual(self._student_row()[5], 0.0)

    # TC045
    def test_TC045_percentage_one_hundred_is_accepted(self):
        self._login()
        response = self.client.post(
            "/student/academic-details",
            data={"percentage": "100", "annual_income": "100000"},
        )
        self.assertEqual(response.status_code, 302)
        self.assertEqual(self._student_row()[5], 100.0)

    # TC046
    def test_TC046_negative_percentage_is_rejected(self):
        self._login()
        response = self.client.post(
            "/student/academic-details",
            data={"percentage": "-1", "annual_income": "100000"},
        )
        self.assertIn("Percentage must be between 0 and 100", response.get_data(as_text=True))
        self.assertEqual(self._student_row()[5], 78.5)

    # TC047
    def test_TC047_percentage_over_one_hundred_is_rejected(self):
        self._login()
        response = self.client.post(
            "/student/academic-details",
            data={"percentage": "100.1", "annual_income": "100000"},
        )
        self.assertIn("Percentage must be between 0 and 100", response.get_data(as_text=True))
        self.assertEqual(self._student_row()[5], 78.5)

    # TC048
    def test_TC048_negative_income_is_rejected(self):
        self._login()
        response = self.client.post(
            "/student/academic-details",
            data={"percentage": "75", "annual_income": "-1"},
        )
        self.assertIn("Annual income cannot be negative", response.get_data(as_text=True))
        self.assertEqual(self._student_row()[6], 180000.0)

    # TC049
    def test_TC049_non_numeric_academic_values_show_controlled_error(self):
        self._login()
        response = self.client.post(
            "/student/academic-details",
            data={"percentage": "abc", "annual_income": "xyz"},
        )
        self.assertIn("Please enter valid academic details", response.get_data(as_text=True))
        self.assertEqual(self._student_row()[5], 78.5)

    # TC050
    def test_TC050_academic_update_resets_eligibility_to_pending(self):
        self._login()
        response = self.client.post(
            "/student/academic-details",
            data={"percentage": "76", "annual_income": "190000"},
        )
        self.assertEqual(response.status_code, 302)
        self.assertIsNone(self._student_row()[7])


class CaseIdTextResult(unittest.TextTestResult):
    def _case_id(self, test):
        method = getattr(test, "_testMethodName", "")
        return method.split("_", 2)[1] if method.startswith("test_TC") else method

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
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(Engine2BatchTests)
    result = CaseIdTextRunner(verbosity=0).run(suite)
    print("\nENGINE 2 BATCH SUMMARY (TC026-TC050)")
    print(f"Passed: {len(result.successes) if hasattr(result, 'successes') else result.testsRun - len(result.failures) - len(result.errors) - len(result.skipped)}")
    print(f"Failed: {len(result.failures)}")
    print(f"Errors: {len(result.errors)}")
    print(f"Skipped: {len(result.skipped)}")
    print("Note: TC001-TC025 were previously completed manually; this script runs TC026-TC050.")
    if not result.wasSuccessful():
        raise SystemExit(1)


if __name__ == "__main__":
    main()
