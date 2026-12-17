"""
Engine 4 automated tests for Scholarship Eligibility Check Register.
Runs TC076-TC100 against a temporary scholarship.db in a temporary folder.
The real project scholarship.db is not modified.

Run from the project folder:
    python run_engine4_tests.py
"""

import contextlib
import io
import os
import sqlite3
import sys
import tempfile
from pathlib import Path


PROJECT_DIR = Path(__file__).resolve().parent
if str(PROJECT_DIR) not in sys.path:
    sys.path.insert(0, str(PROJECT_DIR))

try:
    from engine4.validation import validate_student
    from engine4.reports import generate_report
    from engine4.testing import test_eligibility_results
except Exception as exc:
    print("Could not import the Engine 4 modules.")
    print("Check that engine4 contains validation.py, reports.py and testing.py.")
    print(f"Import error: {exc}")
    raise SystemExit(1)


def check(condition, message):
    """Raise a clear assertion failure when a test condition is not met."""
    if not condition:
        raise AssertionError(message)


def add_students(rows):
    """
    Add rows in the form:
    (name, percentage, annual_income, eligibility)
    """
    conn = sqlite3.connect("scholarship.db")
    conn.executemany(
        """
        INSERT INTO students (name, percentage, annual_income, eligibility)
        VALUES (?, ?, ?, ?)
        """,
        rows,
    )
    conn.commit()
    conn.close()


def capture_output(function):
    stream = io.StringIO()
    with contextlib.redirect_stdout(stream):
        function()
    return stream.getvalue()


def tc076():
    result = validate_student(85, 150000)
    check(result == "Valid student data", f"Unexpected result: {result!r}")


def tc077():
    result = validate_student(None, 150000)
    check(isinstance(result, list) and "Percentage is missing" in result,
          f"Missing percentage not reported: {result!r}")


def tc078():
    result = validate_student(85, None)
    check(isinstance(result, list) and "Annual income is missing" in result,
          f"Missing income not reported: {result!r}")


def tc079():
    result = validate_student(None, None)
    check(isinstance(result, list) and len(result) == 2,
          f"Both missing fields should be reported: {result!r}")


def tc080():
    result = validate_student(-1, 150000)
    check(isinstance(result, list) and
          "Percentage must be between 0 and 100" in result,
          f"Negative percentage was not rejected: {result!r}")


def tc081():
    result = validate_student(100.1, 150000)
    check(isinstance(result, list) and
          "Percentage must be between 0 and 100" in result,
          f"Percentage above 100 was not rejected: {result!r}")


def tc082():
    result = validate_student(0, 150000)
    check(result == "Valid student data", f"0% boundary failed: {result!r}")


def tc083():
    result = validate_student(100, 150000)
    check(result == "Valid student data", f"100% boundary failed: {result!r}")


def tc084():
    result = validate_student(85, -1)
    check(isinstance(result, list) and
          "Annual income cannot be negative" in result,
          f"Negative income was not rejected: {result!r}")


def tc085():
    result = validate_student(85, 0)
    check(result == "Valid student data", f"Zero-income boundary failed: {result!r}")


def tc086():
    result = validate_student(60, 250000)
    check(result == "Valid student data",
          f"Scholarship-rule boundary values should be valid inputs: {result!r}")


def tc087():
    result = validate_student(59.99, 150000)
    check(result == "Valid student data",
          f"Valid percentage below eligibility threshold rejected: {result!r}")


def tc088():
    result = validate_student(85, 250001)
    check(result == "Valid student data",
          f"Valid income above eligibility limit rejected: {result!r}")


def tc089():
    try:
        result = validate_student("eighty", 150000)
    except (TypeError, ValueError) as exc:
        raise AssertionError(
            "Non-numeric percentage causes an exception instead of a "
            f"controlled validation result ({type(exc).__name__})."
        )
    check(isinstance(result, list),
          f"Non-numeric percentage should return a validation error: {result!r}")


def tc090():
    try:
        result = validate_student(85, "one-fifty-thousand")
    except (TypeError, ValueError) as exc:
        raise AssertionError(
            "Non-numeric annual income causes an exception instead of a "
            f"controlled validation result ({type(exc).__name__})."
        )
    check(isinstance(result, list),
          f"Non-numeric annual income should return a validation error: {result!r}")


def tc091():
    output = capture_output(generate_report)
    check("Total Students: 0" in output, "Empty report should show zero students.")
    check("Eligibility Percentage: 0.0 %" in output,
          "Empty report should show 0.0% eligibility.")


def tc092():
    add_students([
        ("Student A", 85, 100000, "Eligible"),
        ("Student B", 40, 300000, "Not Eligible"),
    ])
    output = capture_output(generate_report)
    check("Total Students: 2" in output, "Report total count is incorrect.")


def tc093():
    add_students([
        ("Student A", 85, 100000, "Eligible"),
        ("Student B", 40, 300000, "Not Eligible"),
        ("Student C", 75, 200000, "Eligible"),
    ])
    output = capture_output(generate_report)
    check("Eligible Students: 2" in output, "Eligible count is incorrect.")


def tc094():
    add_students([
        ("Student A", 85, 100000, "Eligible"),
        ("Student B", 40, 300000, "Not Eligible"),
        ("Student C", 50, 100000, "Not Eligible"),
    ])
    output = capture_output(generate_report)
    check("Not Eligible Students: 2" in output,
          "Not Eligible count is incorrect.")


def tc095():
    add_students([
        ("Student A", 85, 100000, "Eligible"),
        ("Student B", 40, 300000, "Not Eligible"),
    ])
    output = capture_output(generate_report)
    check("Eligibility Percentage: 50.0 %" in output,
          "Eligibility percentage should be 50.0%.")


def tc096():
    add_students([
        ("Student A", 85, 100000, "Eligible"),
        ("Student B", 40, 300000, "Not Eligible"),
        ("Student C", 50, 300000, "Not Eligible"),
    ])
    output = capture_output(generate_report)
    check("Eligibility Percentage: 33.33 %" in output,
          "Eligibility percentage should be rounded to two decimal places.")


def tc097():
    add_students([
        ("Student A", 85, 100000, "Eligible"),
        ("Student B", 40, 300000, "Not Eligible"),
        ("Student C", None, 100000, "Incomplete Information"),
    ])
    output = capture_output(generate_report)
    check("Total Students: 3" in output,
          "Report should include incomplete records in the total.")
    check("Eligibility Percentage: 33.33 %" in output,
          "Report denominator should include all student records.")


def tc098():
    add_students([("Eligible Student", 85, 100000, "Eligible")])
    output = capture_output(test_eligibility_results)
    check("Eligible Student - PASS" in output,
          f"Correct eligible record was not reported as PASS: {output!r}")


def tc099():
    add_students([("Not Eligible Student", 40, 300000, "Not Eligible")])
    output = capture_output(test_eligibility_results)
    check("Not Eligible Student - PASS" in output,
          f"Correct not-eligible record was not reported as PASS: {output!r}")


def tc100():
    add_students([
        ("Incomplete Student", None, 100000, "Incomplete Information")
    ])
    output = capture_output(test_eligibility_results)
    check("Incomplete Student - INCOMPLETE DATA" in output,
          f"Incomplete record was not identified: {output!r}")


TESTS = [
    ("TC076", "Validate normal student data", tc076),
    ("TC077", "Detect missing percentage", tc077),
    ("TC078", "Detect missing annual income", tc078),
    ("TC079", "Detect both missing academic fields", tc079),
    ("TC080", "Reject negative percentage", tc080),
    ("TC081", "Reject percentage above 100", tc081),
    ("TC082", "Accept percentage boundary 0", tc082),
    ("TC083", "Accept percentage boundary 100", tc083),
    ("TC084", "Reject negative annual income", tc084),
    ("TC085", "Accept zero annual income", tc085),
    ("TC086", "Validate eligibility-rule boundary inputs", tc086),
    ("TC087", "Accept percentage below eligibility threshold as valid input", tc087),
    ("TC088", "Accept income above eligibility limit as valid input", tc088),
    ("TC089", "Handle non-numeric percentage safely", tc089),
    ("TC090", "Handle non-numeric annual income safely", tc090),
    ("TC091", "Generate report with zero student records", tc091),
    ("TC092", "Report correct total student count", tc092),
    ("TC093", "Report correct eligible student count", tc093),
    ("TC094", "Report correct not-eligible student count", tc094),
    ("TC095", "Calculate eligibility percentage", tc095),
    ("TC096", "Round eligibility percentage to two decimals", tc096),
    ("TC097", "Include incomplete records in report total", tc097),
    ("TC098", "Testing module recognizes eligible result", tc098),
    ("TC099", "Testing module recognizes not-eligible result", tc099),
    ("TC100", "Testing module identifies incomplete record", tc100),
]


def run_one_test(test_id, description, function):
    original_dir = os.getcwd()
    with tempfile.TemporaryDirectory(prefix=f"{test_id}_") as temp_dir:
        try:
            os.chdir(temp_dir)
            conn = sqlite3.connect("scholarship.db")
            conn.execute("""
                CREATE TABLE students (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL,
                    percentage REAL,
                    annual_income REAL,
                    eligibility TEXT
                )
            """)
            conn.commit()
            conn.close()

            function()
            print(f"PASS  {test_id} - {description}")
            return True
        except Exception as exc:
            print(f"FAIL  {test_id} - {description}")
            print(f"      {type(exc).__name__}: {exc}")
            return False
        finally:
            os.chdir(original_dir)


def main():
    print("=" * 70)
    print("ENGINE 4 AUTOMATED TESTS (TC076-TC100)")
    print("Using a temporary database; the real scholarship.db is untouched.")
    print("=" * 70)

    passed = 0
    failed = 0

    for test_id, description, function in TESTS:
        if run_one_test(test_id, description, function):
            passed += 1
        else:
            failed += 1

    print("-" * 70)
    print("ENGINE 4 BATCH SUMMARY (TC076-TC100)")
    print(f"Passed: {passed}")
    print(f"Failed: {failed}")
    print("Errors: 0")
    print("Skipped: 0")
    print(f"Total:  {passed + failed}")
    print("-" * 70)

    if failed:
        print("Some tests need fixes. Review the FAIL details above.")
        raise SystemExit(1)

    print("All Engine 4 tests passed.")
    raise SystemExit(0)


if __name__ == "__main__":
    main()
