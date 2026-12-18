"""
SCHOLARSHIP ELIGIBILITY CHECK REGISTER
AUTOMATED 200-TEST-CASE SUITE (ENGINE 1 & ENGINE 2)

Covers all SRS functional requirements and business rules:
- TC-001 to TC-045 (45): Student & Scholarship Validation (FR2-FR6, FR16, BR1-BR4)
- TC-046 to TC-075 (30): Database Constraints & Integrity (Engine 1 & Engine 2 DB)
- TC-076 to TC-095 (20): Authentication & Role-Based Access Control (FR1, FR17)
- TC-096 to TC-155 (60): Eligibility Evaluation Engine (FR7, FR8, FR14, FR15, BR4-BR7)
- TC-156 to TC-200 (45): Search, Filter, Dashboard, Reports & CSV Export (FR11-FR13, FR18)

Usage:
    pytest test_200_cases.py -v
    python test_200_cases.py        (also exports test_results_200.csv)
"""

from __future__ import annotations

import csv
import sqlite3
import tempfile
from pathlib import Path
from typing import Any, Callable

import pytest

from db_connection import DatabaseConfig, db_session
from eligibility import (
    ADMIN_ROLES,
    STAFF_ROLES,
    PermissionDeniedError,
    RecordNotFoundError,
    ValidationError,
    add_scholarship,
    add_student,
    authenticate_user,
    check_eligibility,
    evaluate_and_save_eligibility,
    export_report_to_csv,
    generate_eligibility_report,
    get_dashboard_summary,
    get_scholarship,
    get_student,
    hash_password,
    list_scholarships,
    list_students,
    require_role,
    search_and_filter_records,
    update_scholarship,
    update_student,
    validate_scholarship_data,
    validate_student_data,
    verify_password,
)


def _fresh_conn(tmpdir: str):
    db_path = Path(tmpdir) / "test_200.db"
    return db_session(DatabaseConfig(backend="sqlite", sqlite_path=db_path))


def _base_student(**overrides: Any) -> dict[str, Any]:
    data: dict[str, Any] = {
        "usn": "01FE24ICA100",
        "name": "Test Student",
        "email": "student100@kle.edu",
        "phone": "9876543210",
        "course": "BCA",
        "semester": 5,
        "marks": 480.0,
        "percentage": 80.0,
        "cgpa": 8.2,
        "category": "OBC",
        "annual_income": 150000.0,
    }
    data.update(overrides)
    return data


def _base_scholarship(**overrides: Any) -> dict[str, Any]:
    data: dict[str, Any] = {
        "scholarship_id": 100,
        "scholarship_name": "Merit Support Scholarship",
        "min_marks": 400.0,
        "min_percentage": 70.0,
        "min_cgpa": 7.0,
        "max_annual_income": 250000.0,
        "eligible_categories": "OBC,SC,ST",
        "eligible_courses": "BCA,BTech",
        "min_semester": 3,
        "max_semester": 6,
    }
    data.update(overrides)
    return data


CaseEntry = tuple[str, str, str, Callable[[], None]]


def _expect_validation_error(fn: Callable[[], Any]) -> None:
    try:
        fn()
    except ValidationError:
        return
    raise AssertionError("Expected ValidationError, but call succeeded.")


def _expect_integrity_error(fn: Callable[[], Any]) -> None:
    try:
        fn()
    except sqlite3.IntegrityError:
        return
    raise AssertionError("Expected sqlite3.IntegrityError, but call succeeded.")


def _expect_permission_error(fn: Callable[[], Any]) -> None:
    try:
        fn()
    except PermissionDeniedError:
        return
    raise AssertionError("Expected PermissionDeniedError, but call succeeded.")


def _expect_not_found(fn: Callable[[], Any]) -> None:
    try:
        fn()
    except RecordNotFoundError:
        return
    raise AssertionError("Expected RecordNotFoundError, but call succeeded.")


def build_200_cases() -> list[CaseEntry]:
    cases: list[CaseEntry] = []

    def add(category: str, desc: str, fn: Callable[[], None]) -> None:
        tc_id = f"TC-{len(cases) + 1:03d}"
        cases.append((tc_id, category, desc, fn))

    # -----------------------------------------------------------------------
    # 1. Validation Rules: TC-001 to TC-045 (45 cases)
    # -----------------------------------------------------------------------
    valid_usns = ["01FE24ICA001", "STU_01-A", "12345678901234567890"]
    for u in valid_usns:
        add("Validation", f"Accept valid USN '{u}'", lambda u=u: _assert_usn_ok(u))

    invalid_usns = ["", "AB", "A" * 21, "01FE@24", None]
    for u in invalid_usns:
        add("Validation", f"Reject invalid USN {u!r}", lambda u=u: _expect_validation_error(lambda: validate_student_data(_base_student(usn=u))))

    invalid_names = ["", None, "N" * 101]
    for nm in invalid_names:
        add("Validation", "Reject invalid name length/empty", lambda nm=nm: _expect_validation_error(lambda: validate_student_data(_base_student(name=nm))))

    valid_emails = ["a@b.com", "USER.Name+1@kle.edu.in", None]
    for em in valid_emails:
        add("Validation", f"Accept valid/optional email {em!r}", lambda em=em: _assert_email_ok(em))

    invalid_emails = ["plainaddress", "@kle.edu", "user@", "user@domain"]
    for em in invalid_emails:
        add("Validation", f"Reject invalid email '{em}'", lambda em=em: _expect_validation_error(lambda: validate_student_data(_base_student(email=em))))

    valid_phones = ["9876543210", "+919876543210", None]
    for ph in valid_phones:
        add("Validation", f"Accept valid/optional phone {ph!r}", lambda ph=ph: _assert_phone_ok(ph))

    invalid_phones = ["12345", "98765abc10"]
    for ph in invalid_phones:
        add("Validation", f"Reject invalid phone '{ph}'", lambda ph=ph: _expect_validation_error(lambda: validate_student_data(_base_student(phone=ph))))

    pct_cases = [(0, True), (50.5, True), (100, True), (-0.01, False), (100.01, False), ("abc", False)]
    for val, ok in pct_cases:
        if ok:
            add("Validation", f"Accept percentage={val}", lambda val=val: _assert_stu_field_ok("percentage", val))
        else:
            add("Validation", f"Reject invalid percentage={val}", lambda val=val: _expect_validation_error(lambda: validate_student_data(_base_student(percentage=val))))

    cgpa_cases = [(0, True), (5.5, True), (10, True), (-0.1, False), (10.01, False), ("bad", False)]
    for val, ok in cgpa_cases:
        if ok:
            add("Validation", f"Accept cgpa={val}", lambda val=val: _assert_stu_field_ok("cgpa", val))
        else:
            add("Validation", f"Reject invalid cgpa={val}", lambda val=val: _expect_validation_error(lambda: validate_student_data(_base_student(cgpa=val))))

    sem_cases = [(1, True), (12, True), (0, False), (13, False), (True, False)]
    for val, ok in sem_cases:
        if ok:
            add("Validation", f"Accept semester={val}", lambda val=val: _assert_stu_field_ok("semester", val))
        else:
            add("Validation", f"Reject invalid semester={val}", lambda val=val: _expect_validation_error(lambda: validate_student_data(_base_student(semester=val))))

    add("Validation", "Accept annual_income=0", lambda: _assert_stu_field_ok("annual_income", 0))
    add("Validation", "Reject negative annual_income=-1", lambda: _expect_validation_error(lambda: validate_student_data(_base_student(annual_income=-1))))
    add("Validation", "Reject negative marks=-0.01", lambda: _expect_validation_error(lambda: validate_student_data(_base_student(marks=-0.01))))
    add("Validation", "Reject scholarship with no criteria (BR4)", lambda: _expect_validation_error(lambda: validate_scholarship_data({"scholarship_name": "No Rules"})))
    add("Validation", "Reject scholarship min_semester > max_semester", lambda: _expect_validation_error(lambda: validate_scholarship_data({"scholarship_name": "Bad Sem", "min_semester": 6, "max_semester": 2})))

    assert len(cases) == 45, f"Expected 45 validation cases, got {len(cases)}"

    # -----------------------------------------------------------------------
    # 2. Database Constraints & CRUD Integrity: TC-046 to TC-075 (30 cases)
    # -----------------------------------------------------------------------
    add("Database", "SQLite auto-seeds 2 users, 6 students, 3 scholarships", _case_seed_counts)
    add("Database", "Reject duplicate student USN at DB layer", lambda: _case_db_bad_sql("INSERT INTO students (usn, name) VALUES ('01FE24ICA001', 'Dup')"))
    add("Database", "Reject duplicate student email at DB layer", lambda: _case_db_bad_sql("INSERT INTO students (usn, name, email) VALUES ('01FE24ICA801', 'Dup', 'rahul@gmail.com')"))
    add("Database", "Reject duplicate user username at DB layer", lambda: _case_db_bad_sql("INSERT INTO users (username, full_name, email, password_hash, role) VALUES ('admin', 'A', 'a2@kle.edu', 'h', 'admin')"))
    add("Database", "Reject invalid user role at DB layer", lambda: _case_db_bad_sql("INSERT INTO users (username, full_name, email, password_hash, role) VALUES ('u2', 'U', 'u2@kle.edu', 'h', 'superuser')"))
    add("Database", "Reject student percentage > 100 at DB layer", lambda: _case_db_bad_sql("INSERT INTO students (usn, name, percentage) VALUES ('01FE24ICA802', 'X', 105)"))
    add("Database", "Reject student percentage < 0 at DB layer", lambda: _case_db_bad_sql("INSERT INTO students (usn, name, percentage) VALUES ('01FE24ICA803', 'X', -1)"))
    add("Database", "Reject student cgpa > 10 at DB layer", lambda: _case_db_bad_sql("INSERT INTO students (usn, name, cgpa) VALUES ('01FE24ICA804', 'X', 10.5)"))
    add("Database", "Reject student cgpa < 0 at DB layer", lambda: _case_db_bad_sql("INSERT INTO students (usn, name, cgpa) VALUES ('01FE24ICA805', 'X', -0.5)"))
    add("Database", "Reject student negative marks at DB layer", lambda: _case_db_bad_sql("INSERT INTO students (usn, name, marks) VALUES ('01FE24ICA806', 'X', -10)"))
    add("Database", "Reject student negative income at DB layer", lambda: _case_db_bad_sql("INSERT INTO students (usn, name, annual_income) VALUES ('01FE24ICA807', 'X', -100)"))
    add("Database", "Reject student semester 0 at DB layer", lambda: _case_db_bad_sql("INSERT INTO students (usn, name, semester) VALUES ('01FE24ICA808', 'X', 0)"))
    add("Database", "Reject student semester 13 at DB layer", lambda: _case_db_bad_sql("INSERT INTO students (usn, name, semester) VALUES ('01FE24ICA809', 'X', 13)"))
    add("Database", "Reject duplicate scholarship name at DB layer", lambda: _case_db_bad_sql("INSERT INTO scholarships (scholarship_name, min_percentage) VALUES ('OBC Vidyasiri Scholarship', 50)"))
    add("Database", "Reject scholarship min_percentage > 100 at DB layer", lambda: _case_db_bad_sql("INSERT INTO scholarships (scholarship_name, min_percentage) VALUES ('S_Bad1', 120)"))
    add("Database", "Reject scholarship min_cgpa > 10 at DB layer", lambda: _case_db_bad_sql("INSERT INTO scholarships (scholarship_name, min_cgpa) VALUES ('S_Bad2', 11)"))
    add("Database", "Reject scholarship negative max_annual_income at DB layer", lambda: _case_db_bad_sql("INSERT INTO scholarships (scholarship_name, max_annual_income) VALUES ('S_Bad3', -5)"))
    add("Database", "Reject scholarship min_semester > max_semester at DB layer", lambda: _case_db_bad_sql("INSERT INTO scholarships (scholarship_name, min_semester, max_semester) VALUES ('S_Bad4', 6, 3)"))
    add("Database", "Reject invalid eligibility status at DB layer", lambda: _case_db_bad_sql("INSERT INTO eligibility_checks (student_id, scholarship_id, status) VALUES (1, 1, 'Pending')"))
    add("Database", "Reject missing student FK in eligibility_checks", lambda: _case_db_bad_sql("INSERT INTO eligibility_checks (student_id, scholarship_id, status) VALUES (9999, 1, 'Eligible')"))
    add("Database", "Reject missing scholarship FK in eligibility_checks", lambda: _case_db_bad_sql("INSERT INTO eligibility_checks (student_id, scholarship_id, status) VALUES (1, 9999, 'Eligible')"))
    add("Database", "Reject duplicate (student_id, scholarship_id) in eligibility_checks", _case_unique_check_pair)
    add("Database", "Allow saving incomplete student record with NULL fields", _case_insert_incomplete_student)
    add("Database", "CRUD add_student and get_student by USN", _case_crud_add_get_student)
    add("Database", "CRUD update_student updates fields cleanly", _case_crud_update_student)
    add("Database", "CRUD update_student rejects empty payload", _case_crud_update_student_empty)
    add("Database", "CRUD get_student raises RecordNotFoundError on missing ID", _case_get_missing_student)
    add("Database", "CRUD add_scholarship and update_scholarship", _case_crud_scholarship)
    add("Database", "CRUD get_scholarship raises RecordNotFoundError on missing ID", _case_get_missing_scholarship)
    add("Database", "Cascade delete removes eligibility checks when student deleted", _case_cascade_delete_student)

    assert len(cases) == 75, f"Expected 75 total cases, got {len(cases)}"

    # -----------------------------------------------------------------------
    # 3. Authentication & Access Control: TC-076 to TC-095 (20 cases)
    # -----------------------------------------------------------------------
    add("Auth", "hash_password generates unique salts per call", _case_hash_salts_unique)
    add("Auth", "hash_password rejects empty password", lambda: _expect_validation_error(lambda: hash_password("")))
    add("Auth", "verify_password succeeds for valid password", lambda: _assert_true(verify_password("Secret@1", hash_password("Secret@1"))))
    add("Auth", "verify_password fails for wrong password", lambda: _assert_false(verify_password("Wrong", hash_password("Secret@1"))))
    add("Auth", "verify_password fails on malformed hash", lambda: _assert_false(verify_password("Secret@1", "not_a_hash")))
    add("Auth", "verify_password fails on unknown algorithm", lambda: _assert_false(verify_password("Secret@1", "md5$100$salt$abcd")))
    add("Auth", "authenticate_user succeeds for admin", lambda: _case_auth("admin", "Admin@123", "admin"))
    add("Auth", "authenticate_user succeeds for staff1", lambda: _case_auth("staff1", "Staff@123", "staff"))
    add("Auth", "authenticate_user trims username whitespace", lambda: _case_auth("  admin  ", "Admin@123", "admin"))
    add("Auth", "authenticate_user rejects wrong admin password", lambda: _case_auth_fail("admin", "wrong"))
    add("Auth", "authenticate_user rejects unknown username", lambda: _case_auth_fail("nobody", "Admin@123"))
    add("Auth", "authenticate_user rejects empty username", lambda: _case_auth_fail("", "Admin@123"))
    add("Auth", "authenticate_user rejects empty password", lambda: _case_auth_fail("admin", ""))
    add("Auth", "require_role allows admin for ADMIN_ROLES", lambda: require_role({"role": "admin"}, ADMIN_ROLES))
    add("Auth", "require_role allows staff for STAFF_ROLES", lambda: require_role({"role": "staff"}, STAFF_ROLES))
    add("Auth", "require_role denies staff for ADMIN_ROLES", lambda: _expect_permission_error(lambda: require_role({"role": "staff"}, ADMIN_ROLES)))
    add("Auth", "require_role denies None user", lambda: _expect_permission_error(lambda: require_role(None, STAFF_ROLES)))
    add("Auth", "staff can add_student when authenticated", _case_staff_can_add_student)
    add("Auth", "staff cannot add_scholarship (Admin only, FR17)", _case_staff_cannot_add_scholarship)
    add("Auth", "staff cannot update_scholarship (Admin only, FR17)", _case_staff_cannot_update_scholarship)

    assert len(cases) == 95, f"Expected 95 total cases, got {len(cases)}"

    # -----------------------------------------------------------------------
    # 4. Eligibility Engine: TC-096 to TC-155 (60 cases)
    # -----------------------------------------------------------------------
    add("Eligibility", "All criteria satisfied -> Eligible", lambda: _assert_elig(_base_student(), _base_scholarship(), "Eligible"))
    add("Eligibility", "Exact marks cutoff == min_marks -> Eligible", lambda: _assert_elig(_base_student(marks=400.0), _base_scholarship(min_marks=400.0), "Eligible"))
    add("Eligibility", "Marks 0.01 below cutoff -> Not Eligible", lambda: _assert_elig(_base_student(marks=399.99), _base_scholarship(min_marks=400.0), "Not Eligible"))
    add("Eligibility", "Zero marks fails positive min_marks cutoff -> Not Eligible", lambda: _assert_elig(_base_student(marks=0.0), _base_scholarship(min_marks=400.0), "Not Eligible"))
    add("Eligibility", "Exact percentage cutoff == min_percentage -> Eligible", lambda: _assert_elig(_base_student(percentage=70.0), _base_scholarship(min_percentage=70.0), "Eligible"))
    add("Eligibility", "Percentage 0.01 below cutoff -> Not Eligible", lambda: _assert_elig(_base_student(percentage=69.99), _base_scholarship(min_percentage=70.0), "Not Eligible"))
    add("Eligibility", "Exact CGPA cutoff == min_cgpa -> Eligible", lambda: _assert_elig(_base_student(cgpa=7.0), _base_scholarship(min_cgpa=7.0), "Eligible"))
    add("Eligibility", "CGPA 0.01 below cutoff -> Not Eligible", lambda: _assert_elig(_base_student(cgpa=6.99), _base_scholarship(min_cgpa=7.0), "Not Eligible"))
    add("Eligibility", "Exact income cutoff == max_annual_income -> Eligible", lambda: _assert_elig(_base_student(annual_income=250000.0), _base_scholarship(max_annual_income=250000.0), "Eligible"))
    add("Eligibility", "Income 0.01 above cutoff -> Not Eligible", lambda: _assert_elig(_base_student(annual_income=250000.01), _base_scholarship(max_annual_income=250000.0), "Not Eligible"))
    add("Eligibility", "Zero annual_income is treated as valid (0 <= limit)", lambda: _assert_elig(_base_student(annual_income=0.0), _base_scholarship(max_annual_income=100000.0), "Eligible"))

    for cat in ["obc", "OBC", "Sc", "st"]:
        add("Eligibility", f"Category '{cat}' matches 'OBC,SC,ST' case-insensitively", lambda cat=cat: _assert_elig(_base_student(category=cat), _base_scholarship(), "Eligible"))
    add("Eligibility", "Category 'General' fails 'OBC,SC,ST'", lambda: _assert_elig(_base_student(category="General"), _base_scholarship(), "Not Eligible"))
    add("Eligibility", "Category 'ALL' allows any category including General", lambda: _assert_elig(_base_student(category="General"), _base_scholarship(eligible_categories="ALL"), "Eligible"))

    for crs in ["bca", "BCA", "btech", "BTech"]:
        add("Eligibility", f"Course '{crs}' matches 'BCA,BTech' case-insensitively", lambda crs=crs: _assert_elig(_base_student(course=crs), _base_scholarship(), "Eligible"))
    add("Eligibility", "Course 'BCom' fails 'BCA,BTech'", lambda: _assert_elig(_base_student(course="BCom"), _base_scholarship(), "Not Eligible"))
    add("Eligibility", "Course 'ALL' allows BCom", lambda: _assert_elig(_base_student(course="BCom"), _base_scholarship(eligible_courses="ALL"), "Eligible"))

    for sem, exp in [(3, "Eligible"), (4, "Eligible"), (6, "Eligible"), (2, "Not Eligible"), (7, "Not Eligible")]:
        add("Eligibility", f"Semester {sem} against range 3-6 -> {exp}", lambda sem=sem, exp=exp: _assert_elig(_base_student(semester=sem), _base_scholarship(), exp))

    missing_fields_list = ["marks", "percentage", "cgpa", "annual_income", "category", "course", "semester"]
    for mf in missing_fields_list:
        add("Eligibility", f"Missing '{mf}' returns Incomplete Information", lambda mf=mf: _assert_incomplete(_base_student(**{mf: None}), _base_scholarship(), [mf]))
        add("Eligibility", f"Blank string '{mf}' returns Incomplete Information", lambda mf=mf: _assert_incomplete(_base_student(**{mf: "  "}), _base_scholarship(), [mf]))

    add("Eligibility", "Multiple missing fields listed together", lambda: _assert_incomplete(_base_student(cgpa=None, annual_income=None, category=None), _base_scholarship(), ["cgpa", "annual_income", "category"]))
    add("Eligibility", "Missing optional field NOT required by scholarship stays Eligible", lambda: _assert_elig(_base_student(marks=None, cgpa=None), _base_scholarship(min_marks=None, min_cgpa=None), "Eligible"))
    add("Eligibility", "Unmet criterion + missing field -> Not Eligible with missing_fields reported", _case_unmet_plus_missing)
    add("Eligibility", "Scholarship with all NULL/ALL criteria raises ValidationError (BR4)", lambda: _expect_validation_error(lambda: check_eligibility(_base_student(), _base_scholarship(min_marks=None, min_percentage=None, min_cgpa=None, max_annual_income=None, eligible_categories="ALL", eligible_courses="ALL", min_semester=None, max_semester=None))))
    add("Eligibility", "Satisfied criteria list contains all 7 checks when Eligible", _case_satisfied_list_count)
    add("Eligibility", "Unmet criteria list records all failing conditions", _case_multiple_unmet)

    add("Eligibility", "Seed Rahul (01FE24ICA001) vs SC/ST -> Not Eligible", lambda: _assert_db_elig(1, 1, "Not Eligible"))
    add("Eligibility", "Seed Rahul (01FE24ICA001) vs OBC Vidyasiri -> Eligible", lambda: _assert_db_elig(1, 2, "Eligible"))
    add("Eligibility", "Seed Rahul (01FE24ICA001) vs Tech Merit -> Eligible", lambda: _assert_db_elig(1, 3, "Eligible"))
    add("Eligibility", "Seed Priya (01FE24ICA002) vs SC/ST -> Eligible", lambda: _assert_db_elig(2, 1, "Eligible"))
    add("Eligibility", "Seed Priya (01FE24ICA002) vs OBC Vidyasiri -> Not Eligible", lambda: _assert_db_elig(2, 2, "Not Eligible"))
    add("Eligibility", "Seed Priya (01FE24ICA002) vs Tech Merit -> Eligible", lambda: _assert_db_elig(2, 3, "Eligible"))
    add("Eligibility", "Seed Amit (01FE24ICA003) vs Tech Merit -> Not Eligible", lambda: _assert_db_elig(3, 3, "Not Eligible"))
    add("Eligibility", "Seed Sneha (01FE24ICA004) vs SC/ST -> Eligible", lambda: _assert_db_elig(4, 1, "Eligible"))
    add("Eligibility", "Seed Arun (01FE24ICA005) vs SC/ST -> Not Eligible", lambda: _assert_db_elig(5, 1, "Not Eligible"))
    add("Eligibility", "Seed Kavya (01FE24ICA006) vs OBC Vidyasiri -> Incomplete Information", lambda: _assert_db_elig(6, 2, "Incomplete Information"))
    add("Eligibility", "Re-evaluating same pair updates row instead of duplicating (BR10)", _case_reevaluate_upserts)
    add("Eligibility", "Updating incomplete student turns Incomplete -> Eligible", _case_update_fixes_incomplete)

    assert len(cases) == 155, f"Expected 155 total cases, got {len(cases)}"

    # -----------------------------------------------------------------------
    # 5. Search, Filter, Dashboard, Reports & CSV: TC-156 to TC-200 (45 cases)
    # -----------------------------------------------------------------------
    search_queries = [
        ("Rahul", 1),
        ("rahul", 1),
        ("RAH", 1),
        ("01FE24ICA001", 1),
        ("01fe24ica002", 1),
        ("ICA00", 6),
        ("a", 6),
    ]
    for q, expected_cnt in search_queries:
        add("SearchFilter", f"Search query '{q}' returns {expected_cnt} student(s)", lambda q=q, expected_cnt=expected_cnt: _assert_search_count(q, expected_cnt))

    add("SearchFilter", "Search query with no match returns []", lambda: _assert_search_count("ZZZZZ", 0))
    add("SearchFilter", "Empty search query returns all 6 students", lambda: _assert_search_count("", 6))
    add("SearchFilter", "Whitespace search query returns all 6 students", lambda: _assert_search_count("   ", 6))

    for status_val, exp_cnt in [("Eligible", 5), ("Not Eligible", 11), ("Incomplete Information", 2)]:
        add("SearchFilter", f"Filter all checks by status='{status_val}' returns {exp_cnt}", lambda sv=status_val, ec=exp_cnt: _assert_filter_count(status=sv, expected=ec))

    for sch_id, exp_cnt in [(1, 6), (2, 6), (3, 6)]:
        add("SearchFilter", f"Filter checks by scholarship_id={sch_id} returns {exp_cnt}", lambda sid=sch_id, ec=exp_cnt: _assert_filter_count(scholarship_id=sid, expected=ec))

    combo_filters = [
        (1, "Eligible", 2),
        (1, "Not Eligible", 4),
        (2, "Eligible", 1),
        (2, "Incomplete Information", 1),
    ]
    for sch_id, sv, exp_cnt in combo_filters:
        add("SearchFilter", f"Filter scholarship={sch_id}, status='{sv}' -> {exp_cnt}", lambda sid=sch_id, sv=sv, ec=exp_cnt: _assert_filter_count(scholarship_id=sid, status=sv, expected=ec))

    add("SearchFilter", "Filter with query + scholarship + status narrows to Kavya", _case_combined_query_filter)
    add("SearchFilter", "Invalid status filter raises ValidationError", _case_invalid_status_filter)
    add("SearchFilter", "list_scholarships(active_only=True) returns active rows", _case_list_active_scholarships)
    add("SearchFilter", "list_students returns sorted list by student_id", _case_list_students_order)

    add("Dashboard", "Dashboard before checks shows 0 total_checks and 6 unchecked", _case_dashboard_before)
    add("Dashboard", "Dashboard after all 18 checks shows 5 Eligible, 11 Not Eligible, 2 Incomplete", _case_dashboard_after)
    add("Dashboard", "Dashboard unchecked_students_count updates to 0 after checks", _case_dashboard_unchecked_zero)
    add("Dashboard", "Dashboard increments total_students after adding student", _case_dashboard_after_add_student)
    add("Dashboard", "Dashboard increments total_scholarships after adding scholarship", _case_dashboard_after_add_scholarship)
    add("Report", "generate_eligibility_report returns all 18 rows", lambda: _assert_report_count(None, None, 18))
    add("Report", "generate_eligibility_report filtered by scholarship_id=2 returns 6 rows", lambda: _assert_report_count(2, None, 6))
    add("Report", "generate_eligibility_report filtered by status='Eligible' returns 5 rows", lambda: _assert_report_count(None, "Eligible", 5))
    add("Report", "generate_eligibility_report filtered by status='Incomplete Information' returns 2 rows", lambda: _assert_report_count(None, "Incomplete Information", 2))
    add("Report", "Report rows deserialize satisfied_criteria as Python list", _case_report_list_types)
    add("Report", "Report rows deserialize missing_fields as Python list", _case_report_missing_list)
    add("Report", "Report uses latest updated student data (BR10)", _case_report_reflects_update)
    add("CSVExport", "export_report_to_csv writes exact SRS header columns", _case_csv_headers)
    add("CSVExport", "export_report_to_csv includes 1 header + 18 data rows", _case_csv_row_count)
    add("CSVExport", "export_report_to_csv handles empty report gracefully", _case_csv_empty)
    add("CSVExport", "export_report_to_csv joins criteria lists with semicolons", _case_csv_criteria_join)
    add("CSVExport", "export_report_to_csv preserves USN and status values", _case_csv_values)
    add("CSVExport", "export_report_to_csv escapes commas in scholarship descriptions/names", _case_csv_comma_escaping)
    add("EndToEnd", "Full workflow: Admin creates scholarship, Staff adds student & checks -> Eligible", _case_e2e_admin_staff_flow)
    add("EndToEnd", "Full workflow: Staff adds incomplete student -> Incomplete -> updates -> Eligible", _case_e2e_incomplete_to_eligible)
    add("EndToEnd", "get_student validation error when neither id nor usn passed", _case_get_student_missing_args)

    assert len(cases) == 200, f"Expected 200 total cases, got {len(cases)}"
    return cases


# ---------------------------------------------------------------------------
# Helper assertion functions
# ---------------------------------------------------------------------------

def _assert_usn_ok(usn: str) -> None:
    cleaned = validate_student_data(_base_student(usn=usn))
    assert cleaned["usn"] == usn.strip().upper()


def _assert_email_ok(email: str | None) -> None:
    cleaned = validate_student_data(_base_student(email=email))
    expected = email.strip().lower() if email and email.strip() else None
    assert cleaned["email"] == expected


def _assert_phone_ok(phone: str | None) -> None:
    cleaned = validate_student_data(_base_student(phone=phone))
    if phone and phone.strip():
        assert cleaned["phone"] == phone.strip().replace(" ", "").replace("-", "")
    else:
        assert cleaned["phone"] is None


def _assert_stu_field_ok(field: str, val: Any) -> None:
    cleaned = validate_student_data(_base_student(**{field: val}))
    assert cleaned[field] is not None


def _assert_true(cond: bool) -> None:
    assert cond is True


def _assert_false(cond: bool) -> None:
    assert cond is False


def _case_seed_counts() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        with _fresh_conn(tmp) as conn:
            assert len(list_students(conn)) == 6
            assert len(list_scholarships(conn)) == 3
            assert authenticate_user(conn, "admin", "Admin@123") is not None


def _case_db_bad_sql(sql: str) -> None:
    with tempfile.TemporaryDirectory() as tmp:
        with _fresh_conn(tmp) as conn:
            _expect_integrity_error(lambda: conn.execute(sql))


def _case_unique_check_pair() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        with _fresh_conn(tmp) as conn:
            conn.execute("INSERT INTO eligibility_checks (student_id, scholarship_id, status) VALUES (1, 1, 'Eligible')")
            _expect_integrity_error(lambda: conn.execute("INSERT INTO eligibility_checks (student_id, scholarship_id, status) VALUES (1, 1, 'Not Eligible')"))


def _case_insert_incomplete_student() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        with _fresh_conn(tmp) as conn:
            stu = add_student(conn, {"usn": "01FE24ICA777", "name": "Partial"})
            assert stu["annual_income"] is None and stu["cgpa"] is None


def _case_crud_add_get_student() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        with _fresh_conn(tmp) as conn:
            stu = add_student(conn, _base_student(usn="01fe24ica700", email="s700@kle.edu"))
            fetched = get_student(conn, usn="01FE24ICA700")
            assert fetched["student_id"] == stu["student_id"]


def _case_crud_update_student() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        with _fresh_conn(tmp) as conn:
            updated = update_student(conn, 1, {"percentage": 88.5, "annual_income": 140000})
            assert updated["percentage"] == 88.5 and updated["annual_income"] == 140000.0


def _case_crud_update_student_empty() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        with _fresh_conn(tmp) as conn:
            _expect_validation_error(lambda: update_student(conn, 1, {}))


def _case_get_missing_student() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        with _fresh_conn(tmp) as conn:
            _expect_not_found(lambda: get_student(conn, student_id=99999))


def _case_crud_scholarship() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        with _fresh_conn(tmp) as conn:
            sch = add_scholarship(conn, {"scholarship_name": "New Award", "min_percentage": 75})
            upd = update_scholarship(conn, sch["scholarship_id"], {"min_percentage": 80})
            assert upd["min_percentage"] == 80.0


def _case_get_missing_scholarship() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        with _fresh_conn(tmp) as conn:
            _expect_not_found(lambda: get_scholarship(conn, 99999))


def _case_cascade_delete_student() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        with _fresh_conn(tmp) as conn:
            evaluate_and_save_eligibility(conn, 1, 2)
            conn.execute("DELETE FROM students WHERE student_id = 1")
            assert get_dashboard_summary(conn)["total_checks"] == 0


def _case_hash_salts_unique() -> None:
    assert hash_password("Test@123") != hash_password("Test@123")


def _case_auth(username: str, password: str, expected_role: str) -> None:
    with tempfile.TemporaryDirectory() as tmp:
        with _fresh_conn(tmp) as conn:
            user = authenticate_user(conn, username, password)
            assert user is not None and user["role"] == expected_role


def _case_auth_fail(username: str, password: str) -> None:
    with tempfile.TemporaryDirectory() as tmp:
        with _fresh_conn(tmp) as conn:
            assert authenticate_user(conn, username, password) is None


def _case_staff_can_add_student() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        with _fresh_conn(tmp) as conn:
            staff = authenticate_user(conn, "staff1", "Staff@123")
            stu = add_student(conn, _base_student(usn="01FE24ICA711", email="s711@kle.edu"), current_user=staff)
            assert stu["usn"] == "01FE24ICA711"


def _case_staff_cannot_add_scholarship() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        with _fresh_conn(tmp) as conn:
            staff = authenticate_user(conn, "staff1", "Staff@123")
            _expect_permission_error(lambda: add_scholarship(conn, {"scholarship_name": "Blocked", "min_percentage": 60}, current_user=staff))


def _case_staff_cannot_update_scholarship() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        with _fresh_conn(tmp) as conn:
            staff = authenticate_user(conn, "staff1", "Staff@123")
            _expect_permission_error(lambda: update_scholarship(conn, 1, {"min_percentage": 60}, current_user=staff))


def _assert_elig(student: dict[str, Any], scholarship: dict[str, Any], expected_status: str) -> None:
    res = check_eligibility(student, scholarship)
    assert res["status"] == expected_status, res


def _assert_incomplete(student: dict[str, Any], scholarship: dict[str, Any], expected_missing: list[str]) -> None:
    res = check_eligibility(student, scholarship)
    assert res["status"] == "Incomplete Information", res
    for field in expected_missing:
        assert field in res["missing_fields"], res


def _case_unmet_plus_missing() -> None:
    res = check_eligibility(_base_student(percentage=40.0, annual_income=None), _base_scholarship(min_percentage=70.0))
    assert res["status"] == "Not Eligible"
    assert "annual_income" in res["missing_fields"]
    assert len(res["unmet_criteria"]) >= 1


def _case_satisfied_list_count() -> None:
    res = check_eligibility(_base_student(), _base_scholarship())
    assert res["status"] == "Eligible" and len(res["satisfied_criteria"]) == 7


def _case_multiple_unmet() -> None:
    res = check_eligibility(_base_student(marks=200, percentage=40, cgpa=4.0, annual_income=900000, category="General", course="BCom", semester=1), _base_scholarship())
    assert res["status"] == "Not Eligible" and len(res["unmet_criteria"]) == 7


def _assert_db_elig(stu_id: int, sch_id: int, expected: str) -> None:
    with tempfile.TemporaryDirectory() as tmp:
        with _fresh_conn(tmp) as conn:
            res = evaluate_and_save_eligibility(conn, stu_id, sch_id)
            assert res["status"] == expected


def _case_reevaluate_upserts() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        with _fresh_conn(tmp) as conn:
            evaluate_and_save_eligibility(conn, 1, 2)
            evaluate_and_save_eligibility(conn, 1, 2)
            assert get_dashboard_summary(conn)["total_checks"] == 1


def _case_update_fixes_incomplete() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        with _fresh_conn(tmp) as conn:
            r1 = evaluate_and_save_eligibility(conn, 6, 2)
            assert r1["status"] == "Incomplete Information"
            update_student(conn, 6, {"cgpa": 8.0, "annual_income": 150000})
            r2 = evaluate_and_save_eligibility(conn, 6, 2)
            assert r2["status"] == "Eligible"


def _evaluate_all(conn: Any) -> None:
    for stu in list_students(conn):
        for sch in list_scholarships(conn):
            evaluate_and_save_eligibility(conn, stu["student_id"], sch["scholarship_id"])


def _assert_search_count(query: str, expected: int) -> None:
    with tempfile.TemporaryDirectory() as tmp:
        with _fresh_conn(tmp) as conn:
            assert len(search_and_filter_records(conn, query=query)) == expected


def _assert_filter_count(scholarship_id: int | None = None, status: str | None = None, expected: int = 0) -> None:
    with tempfile.TemporaryDirectory() as tmp:
        with _fresh_conn(tmp) as conn:
            _evaluate_all(conn)
            rows = search_and_filter_records(conn, scholarship_id=scholarship_id, status=status)
            assert len(rows) == expected


def _case_combined_query_filter() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        with _fresh_conn(tmp) as conn:
            _evaluate_all(conn)
            rows = search_and_filter_records(conn, query="006", scholarship_id=2, status="Incomplete Information")
            assert len(rows) == 1 and rows[0]["name"] == "Kavya"


def _case_invalid_status_filter() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        with _fresh_conn(tmp) as conn:
            _expect_validation_error(lambda: search_and_filter_records(conn, status="Approved"))


def _case_list_active_scholarships() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        with _fresh_conn(tmp) as conn:
            assert len(list_scholarships(conn, active_only=True)) == 3


def _case_list_students_order() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        with _fresh_conn(tmp) as conn:
            ids = [s["student_id"] for s in list_students(conn)]
            assert ids == sorted(ids)


def _case_dashboard_before() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        with _fresh_conn(tmp) as conn:
            d = get_dashboard_summary(conn)
            assert d["total_checks"] == 0 and d["unchecked_students_count"] == 6


def _case_dashboard_after() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        with _fresh_conn(tmp) as conn:
            _evaluate_all(conn)
            d = get_dashboard_summary(conn)
            assert d["eligible_count"] == 5 and d["not_eligible_count"] == 11 and d["incomplete_count"] == 2


def _case_dashboard_unchecked_zero() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        with _fresh_conn(tmp) as conn:
            _evaluate_all(conn)
            assert get_dashboard_summary(conn)["unchecked_students_count"] == 0


def _case_dashboard_after_add_student() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        with _fresh_conn(tmp) as conn:
            add_student(conn, _base_student(usn="01FE24ICA750", email="s750@kle.edu"))
            assert get_dashboard_summary(conn)["total_students"] == 7


def _case_dashboard_after_add_scholarship() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        with _fresh_conn(tmp) as conn:
            add_scholarship(conn, {"scholarship_name": "Extra Sch", "min_percentage": 60})
            assert get_dashboard_summary(conn)["total_scholarships"] == 4


def _assert_report_count(sch_id: int | None, status: str | None, expected: int) -> None:
    with tempfile.TemporaryDirectory() as tmp:
        with _fresh_conn(tmp) as conn:
            _evaluate_all(conn)
            assert len(generate_eligibility_report(conn, scholarship_id=sch_id, status=status)) == expected


def _case_report_list_types() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        with _fresh_conn(tmp) as conn:
            _evaluate_all(conn)
            rep = generate_eligibility_report(conn, scholarship_id=2, status="Eligible")
            assert isinstance(rep[0]["satisfied_criteria"], list) and len(rep[0]["satisfied_criteria"]) > 0


def _case_report_missing_list() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        with _fresh_conn(tmp) as conn:
            _evaluate_all(conn)
            rep = generate_eligibility_report(conn, scholarship_id=2, status="Incomplete Information")
            assert rep[0]["missing_fields"] == ["cgpa", "annual_income"]


def _case_report_reflects_update() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        with _fresh_conn(tmp) as conn:
            evaluate_and_save_eligibility(conn, 6, 2)
            update_student(conn, 6, {"cgpa": 8.5, "annual_income": 150000})
            evaluate_and_save_eligibility(conn, 6, 2)
            rep = generate_eligibility_report(conn, scholarship_id=2, status="Eligible")
            assert any(r["usn"] == "01FE24ICA006" for r in rep)


def _case_csv_headers() -> None:
    csv_text = export_report_to_csv([])
    assert csv_text.splitlines()[0].startswith("USN,Student Name,Course,Semester,Category,Percentage,CGPA,Annual Income,Scholarship,Eligibility Status")


def _case_csv_row_count() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        with _fresh_conn(tmp) as conn:
            _evaluate_all(conn)
            csv_text = export_report_to_csv(generate_eligibility_report(conn))
            assert len(csv_text.strip().splitlines()) == 19


def _case_csv_empty() -> None:
    assert len(export_report_to_csv([]).strip().splitlines()) == 1


def _case_csv_criteria_join() -> None:
    csv_text = export_report_to_csv([{"usn": "U1", "student_name": "A", "scholarship_name": "S", "status": "Eligible", "satisfied_criteria": ["C1", "C2"], "unmet_criteria": [], "missing_fields": []}])
    assert "C1; C2" in csv_text


def _case_csv_values() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        with _fresh_conn(tmp) as conn:
            _evaluate_all(conn)
            csv_text = export_report_to_csv(generate_eligibility_report(conn, scholarship_id=2))
            assert "01FE24ICA001" in csv_text and "Incomplete Information" in csv_text


def _case_csv_comma_escaping() -> None:
    csv_text = export_report_to_csv([{"usn": "U1", "student_name": "Doe, Jane", "scholarship_name": "S", "status": "Eligible", "satisfied_criteria": [], "unmet_criteria": [], "missing_fields": []}])
    assert '"Doe, Jane"' in csv_text


def _case_e2e_admin_staff_flow() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        with _fresh_conn(tmp) as conn:
            admin = authenticate_user(conn, "admin", "Admin@123")
            staff = authenticate_user(conn, "staff1", "Staff@123")
            sch = add_scholarship(conn, {"scholarship_name": "KLE Merit", "min_cgpa": 8.0, "eligible_courses": "BCA"}, current_user=admin)
            stu = add_student(conn, _base_student(usn="01FE24ICA888", email="s888@kle.edu", cgpa=8.5, course="BCA"), current_user=staff)
            res = evaluate_and_save_eligibility(conn, stu["student_id"], sch["scholarship_id"], current_user=staff)
            assert res["status"] == "Eligible"


def _case_e2e_incomplete_to_eligible() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        with _fresh_conn(tmp) as conn:
            staff = authenticate_user(conn, "staff1", "Staff@123")
            stu = add_student(conn, {"usn": "01FE24ICA889", "name": "New", "course": "BCA", "category": "OBC", "percentage": 80, "semester": 5}, current_user=staff)
            r1 = evaluate_and_save_eligibility(conn, stu["student_id"], 2, current_user=staff)
            assert r1["status"] == "Incomplete Information"
            update_student(conn, stu["student_id"], {"marks": 480, "cgpa": 8.1, "annual_income": 120000}, current_user=staff)
            r2 = evaluate_and_save_eligibility(conn, stu["student_id"], 2, current_user=staff)
            assert r2["status"] == "Eligible"


def _case_get_student_missing_args() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        with _fresh_conn(tmp) as conn:
            _expect_validation_error(lambda: get_student(conn))


ALL_200_CASES = build_200_cases()


@pytest.mark.parametrize(
    "tc_id,category,description,test_fn",
    ALL_200_CASES,
    ids=[tc[0] for tc in ALL_200_CASES],
)
def test_scholarship_system_200_cases(
    tc_id: str, category: str, description: str, test_fn: Callable[[], None]
) -> None:
    test_fn()


def run_and_export_csv(output_path: Path | None = None) -> tuple[int, int]:
    """Run all 200 test cases and export a CSV test execution report."""
    csv_path = output_path or (Path(__file__).resolve().parent / "test_results_200.csv")
    passed = 0
    failed = 0
    rows: list[list[str]] = []

    for tc_id, category, description, test_fn in ALL_200_CASES:
        try:
            test_fn()
            status = "PASS"
            details = "Assertion passed"
            passed += 1
        except Exception as exc:
            status = "FAIL"
            details = str(exc)
            failed += 1
        rows.append([tc_id, category, description, status, details])

    with csv_path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh)
        writer.writerow(["Test ID", "Category", "Description", "Result", "Details"])
        writer.writerows(rows)

    print(f"Executed {len(ALL_200_CASES)} test cases -> Passed: {passed}, Failed: {failed}")
    print(f"CSV report saved to: {csv_path}")
    return passed, failed


if __name__ == "__main__":
    run_and_export_csv()
