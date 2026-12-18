"""
SCHOLARSHIP ELIGIBILITY CHECK REGISTER
ENGINE 2: CORE BUSINESS LOGIC MODULE

Implements SRS Functional Requirements & Business Rules:
- FR1 & FR17: User authentication & role-based access control
- FR2, FR3, FR4, FR9, FR10, FR16: Student record validation & CRUD
- FR5, FR6: Scholarship & eligibility criteria management
- FR7, FR8, FR14, FR15: Eligibility checking, missing field detection, criteria results
- FR11, FR12, FR13, FR18: Search/filter, dashboard summary, reports & CSV export
"""

from __future__ import annotations

import csv
import hashlib
import hmac
import io
import json
import os
import re
from typing import Any

from db_connection import db_session, execute_write, query_all, query_one

VALID_STATUSES = ("Eligible", "Not Eligible", "Incomplete Information")
ADMIN_ROLES = ("admin",)
STAFF_ROLES = ("admin", "staff")

USN_PATTERN = re.compile(r"^[A-Za-z0-9_-]{3,20}$")
EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
PHONE_PATTERN = re.compile(r"^\+?[0-9]{10,15}$")


class ValidationError(ValueError):
    """Raised when input data violates SRS format or business validation rules."""


class PermissionDeniedError(PermissionError):
    """Raised when a user lacks permission for an operation (FR17)."""


class RecordNotFoundError(LookupError):
    """Raised when a requested student, scholarship, or user does not exist."""


# ---------------------------------------------------------------------------
# FR1 & FR17: Authentication & Access Control
# ---------------------------------------------------------------------------

def hash_password(password: str, salt: str | None = None) -> str:
    """Hash a plaintext password using PBKDF2-HMAC-SHA256."""
    if not password or not isinstance(password, str):
        raise ValidationError("Password must be a non-empty string.")
    salt_value = salt or os.urandom(16).hex()
    digest = hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), salt_value.encode("utf-8"), 100000
    ).hex()
    return f"pbkdf2_sha256$100000${salt_value}${digest}"


def verify_password(password: str, stored_hash: str) -> bool:
    """Verify a plaintext password against a stored PBKDF2-SHA256 hash."""
    try:
        algorithm, iter_str, salt_value, expected_hex = stored_hash.split("$", 3)
        if algorithm != "pbkdf2_sha256":
            return False
        iterations = int(iter_str)
    except (ValueError, AttributeError):
        return False

    actual_hex = hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), salt_value.encode("utf-8"), iterations
    ).hex()
    return hmac.compare_digest(actual_hex, expected_hex)


def authenticate_user(conn: Any, username: str, password: str) -> dict[str, Any] | None:
    """Validate user credentials and return safe user metadata on success."""
    if not username or not password:
        return None
    user = query_one(
        conn,
        "SELECT user_id, username, full_name, email, password_hash, role FROM users WHERE username = ?",
        (username.strip(),),
    )
    if not user or not verify_password(password, user["password_hash"]):
        return None
    return {
        "user_id": user["user_id"],
        "username": user["username"],
        "full_name": user["full_name"],
        "email": user["email"],
        "role": user["role"],
    }


def require_role(current_user: dict[str, Any] | None, allowed_roles: tuple[str, ...]) -> None:
    """Enforce role-based access control when a user context is provided."""
    if current_user is None or current_user.get("role") not in allowed_roles:
        raise PermissionDeniedError(
            f"Access denied. Required role: {', '.join(allowed_roles)}."
        )


# ---------------------------------------------------------------------------
# FR16 & Business Rules 1-3: Input Validation Helpers
# ---------------------------------------------------------------------------

def _clean_optional_str(value: Any) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    return text if text != "" else None


def _parse_optional_float(
    value: Any,
    field_name: str,
    min_val: float | None = None,
    max_val: float | None = None,
) -> float | None:
    if value is None or (isinstance(value, str) and value.strip() == ""):
        return None
    try:
        num = float(value)
    except (TypeError, ValueError) as exc:
        raise ValidationError(f"{field_name} must be a valid numeric value.") from exc
    if min_val is not None and num < min_val:
        raise ValidationError(f"{field_name} must be >= {min_val}.")
    if max_val is not None and num > max_val:
        raise ValidationError(f"{field_name} must be <= {max_val}.")
    return round(num, 2)


def _parse_optional_int(
    value: Any,
    field_name: str,
    min_val: int | None = None,
    max_val: int | None = None,
) -> int | None:
    if value is None or (isinstance(value, str) and value.strip() == ""):
        return None
    try:
        if isinstance(value, bool):
            raise ValueError("Boolean is not an integer")
        num = int(value)
    except (TypeError, ValueError) as exc:
        raise ValidationError(f"{field_name} must be a valid integer.") from exc
    if min_val is not None and num < min_val:
        raise ValidationError(f"{field_name} must be >= {min_val}.")
    if max_val is not None and num > max_val:
        raise ValidationError(f"{field_name} must be <= {max_val}.")
    return num


def validate_student_data(data: dict[str, Any], partial: bool = False) -> dict[str, Any]:
    """Validate and normalize student fields according to SRS FR2-FR4 and FR16."""
    errors: list[str] = []
    cleaned: dict[str, Any] = {}

    if not partial or "usn" in data:
        usn = _clean_optional_str(data.get("usn"))
        if not usn:
            errors.append("USN is required.")
        elif not USN_PATTERN.match(usn):
            errors.append("USN must be 3-20 alphanumeric characters (hyphens/underscores allowed).")
        else:
            cleaned["usn"] = usn.upper()

    if not partial or "name" in data:
        name = _clean_optional_str(data.get("name"))
        if not name:
            errors.append("Student name is required.")
        elif len(name) > 100:
            errors.append("Student name must be 100 characters or fewer.")
        else:
            cleaned["name"] = name

    if not partial or "email" in data:
        email = _clean_optional_str(data.get("email"))
        if email is not None and not EMAIL_PATTERN.match(email):
            errors.append("Email address format is invalid.")
        else:
            cleaned["email"] = email.lower() if email else None

    if not partial or "phone" in data:
        phone = _clean_optional_str(data.get("phone"))
        if phone is not None and not PHONE_PATTERN.match(phone.replace(" ", "").replace("-", "")):
            errors.append("Phone number must contain 10-15 digits.")
        else:
            cleaned["phone"] = phone.replace(" ", "").replace("-", "") if phone else None

    if not partial or "course" in data:
        course = _clean_optional_str(data.get("course"))
        if course is not None and len(course) > 50:
            errors.append("Course must be 50 characters or fewer.")
        else:
            cleaned["course"] = course

    if not partial or "category" in data:
        category = _clean_optional_str(data.get("category"))
        if category is not None and len(category) > 30:
            errors.append("Category must be 30 characters or fewer.")
        else:
            cleaned["category"] = category

    numeric_specs = [
        ("semester", _parse_optional_int, {"min_val": 1, "max_val": 12}),
        ("marks", _parse_optional_float, {"min_val": 0.0, "max_val": None}),
        ("percentage", _parse_optional_float, {"min_val": 0.0, "max_val": 100.0}),
        ("cgpa", _parse_optional_float, {"min_val": 0.0, "max_val": 10.0}),
        ("annual_income", _parse_optional_float, {"min_val": 0.0, "max_val": None}),
    ]
    for field, parser, bounds in numeric_specs:
        if not partial or field in data:
            try:
                cleaned[field] = parser(data.get(field), field, **bounds)
            except ValidationError as exc:
                errors.append(str(exc))

    if errors:
        raise ValidationError(" ".join(errors))
    return cleaned


def _normalize_csv_list(value: Any, default: str | None = "ALL") -> str | None:
    text = _clean_optional_str(value)
    if text is None:
        return default
    items = [item.strip() for item in text.split(",") if item.strip()]
    if not items:
        return default
    if any(item.upper() == "ALL" for item in items):
        return "ALL"
    return ",".join(items)


def validate_scholarship_data(data: dict[str, Any], partial: bool = False) -> dict[str, Any]:
    """Validate scholarship details and eligibility criteria (FR5, FR6, BR4)."""
    errors: list[str] = []
    cleaned: dict[str, Any] = {}

    if not partial or "scholarship_name" in data:
        sch_name = _clean_optional_str(data.get("scholarship_name"))
        if not sch_name:
            errors.append("Scholarship name is required.")
        elif len(sch_name) > 150:
            errors.append("Scholarship name must be 150 characters or fewer.")
        else:
            cleaned["scholarship_name"] = sch_name

    if not partial or "description" in data:
        cleaned["description"] = _clean_optional_str(data.get("description"))

    numeric_specs = [
        ("min_marks", _parse_optional_float, {"min_val": 0.0, "max_val": None}),
        ("min_percentage", _parse_optional_float, {"min_val": 0.0, "max_val": 100.0}),
        ("min_cgpa", _parse_optional_float, {"min_val": 0.0, "max_val": 10.0}),
        ("max_annual_income", _parse_optional_float, {"min_val": 0.0, "max_val": None}),
        ("min_semester", _parse_optional_int, {"min_val": 1, "max_val": 12}),
        ("max_semester", _parse_optional_int, {"min_val": 1, "max_val": 12}),
    ]
    for field, parser, bounds in numeric_specs:
        if not partial or field in data:
            try:
                cleaned[field] = parser(data.get(field), field, **bounds)
            except ValidationError as exc:
                errors.append(str(exc))

    min_sem = cleaned.get("min_semester")
    max_sem = cleaned.get("max_semester")
    if min_sem is not None and max_sem is not None and min_sem > max_sem:
        errors.append("min_semester cannot exceed max_semester.")

    if not partial or "eligible_categories" in data:
        cleaned["eligible_categories"] = _normalize_csv_list(
            data.get("eligible_categories"), default="ALL"
        )
    if not partial or "eligible_courses" in data:
        cleaned["eligible_courses"] = _normalize_csv_list(
            data.get("eligible_courses"), default="ALL"
        )

    if not partial:
        has_criterion = any(
            [
                cleaned.get("min_marks") is not None,
                cleaned.get("min_percentage") is not None,
                cleaned.get("min_cgpa") is not None,
                cleaned.get("max_annual_income") is not None,
                cleaned.get("min_semester") is not None,
                cleaned.get("max_semester") is not None,
                (cleaned.get("eligible_categories") or "ALL").upper() != "ALL",
                (cleaned.get("eligible_courses") or "ALL").upper() != "ALL",
            ]
        )
        if not has_criterion:
            errors.append(
                "At least one eligibility criterion must be configured for a scholarship."
            )

    if errors:
        raise ValidationError(" ".join(errors))
    return cleaned


# ---------------------------------------------------------------------------
# FR2-FR6, FR9-FR10: Student & Scholarship CRUD
# ---------------------------------------------------------------------------

def add_student(
    conn: Any, data: dict[str, Any], current_user: dict[str, Any] | None = None
) -> dict[str, Any]:
    """Insert a validated student record and return the stored row."""
    if current_user is not None:
        require_role(current_user, STAFF_ROLES)

    cleaned = validate_student_data(data, partial=False)
    student_id = execute_write(
        conn,
        """
        INSERT INTO students
        (usn, name, email, phone, course, semester, marks, percentage, cgpa, category, annual_income)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            cleaned["usn"],
            cleaned["name"],
            cleaned.get("email"),
            cleaned.get("phone"),
            cleaned.get("course"),
            cleaned.get("semester"),
            cleaned.get("marks"),
            cleaned.get("percentage"),
            cleaned.get("cgpa"),
            cleaned.get("category"),
            cleaned.get("annual_income"),
        ),
    )
    return get_student(conn, student_id=student_id)


def update_student(
    conn: Any,
    student_id: int,
    data: dict[str, Any],
    current_user: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Update existing student fields and return the updated record (FR10)."""
    if current_user is not None:
        require_role(current_user, STAFF_ROLES)

    get_student(conn, student_id=student_id)
    cleaned = validate_student_data(data, partial=True)
    if not cleaned:
        raise ValidationError("No valid fields provided for update.")

    assignments = ", ".join(f"{col} = ?" for col in cleaned)
    params = tuple(cleaned.values()) + (student_id,)
    execute_write(
        conn,
        f"UPDATE students SET {assignments}, updated_at = CURRENT_TIMESTAMP WHERE student_id = ?",
        params,
    )
    return get_student(conn, student_id=student_id)


def get_student(
    conn: Any, student_id: int | None = None, usn: str | None = None
) -> dict[str, Any]:
    """Fetch a single student by student_id or USN."""
    if student_id is not None:
        row = query_one(conn, "SELECT * FROM students WHERE student_id = ?", (student_id,))
    elif usn is not None:
        row = query_one(conn, "SELECT * FROM students WHERE usn = ?", (usn.strip().upper(),))
    else:
        raise ValidationError("Provide either student_id or usn.")

    if row is None:
        raise RecordNotFoundError("Student record not found.")
    return row


def list_students(conn: Any) -> list[dict[str, Any]]:
    """Return all student records ordered by student_id."""
    return query_all(conn, "SELECT * FROM students ORDER BY student_id ASC")


def add_scholarship(
    conn: Any, data: dict[str, Any], current_user: dict[str, Any] | None = None
) -> dict[str, Any]:
    """Create a scholarship with configured eligibility criteria (FR5, FR6)."""
    if current_user is not None:
        require_role(current_user, ADMIN_ROLES)

    cleaned = validate_scholarship_data(data, partial=False)
    scholarship_id = execute_write(
        conn,
        """
        INSERT INTO scholarships
        (scholarship_name, description, min_marks, min_percentage, min_cgpa,
         max_annual_income, eligible_categories, eligible_courses, min_semester, max_semester)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            cleaned["scholarship_name"],
            cleaned.get("description"),
            cleaned.get("min_marks"),
            cleaned.get("min_percentage"),
            cleaned.get("min_cgpa"),
            cleaned.get("max_annual_income"),
            cleaned.get("eligible_categories", "ALL"),
            cleaned.get("eligible_courses", "ALL"),
            cleaned.get("min_semester"),
            cleaned.get("max_semester"),
        ),
    )
    return get_scholarship(conn, scholarship_id)


def update_scholarship(
    conn: Any,
    scholarship_id: int,
    data: dict[str, Any],
    current_user: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Update an existing scholarship's details or criteria (FR6)."""
    if current_user is not None:
        require_role(current_user, ADMIN_ROLES)

    existing = get_scholarship(conn, scholarship_id)
    cleaned = validate_scholarship_data(data, partial=True)
    if not cleaned:
        raise ValidationError("No valid fields provided for scholarship update.")

    merged = {**existing, **cleaned}
    min_sem = merged.get("min_semester")
    max_sem = merged.get("max_semester")
    if min_sem is not None and max_sem is not None and min_sem > max_sem:
        raise ValidationError("min_semester cannot exceed max_semester.")

    assignments = ", ".join(f"{col} = ?" for col in cleaned)
    params = tuple(cleaned.values()) + (scholarship_id,)
    execute_write(
        conn,
        f"UPDATE scholarships SET {assignments}, updated_at = CURRENT_TIMESTAMP WHERE scholarship_id = ?",
        params,
    )
    return get_scholarship(conn, scholarship_id)


def get_scholarship(conn: Any, scholarship_id: int) -> dict[str, Any]:
    """Fetch a single scholarship by ID."""
    row = query_one(
        conn, "SELECT * FROM scholarships WHERE scholarship_id = ?", (scholarship_id,)
    )
    if row is None:
        raise RecordNotFoundError("Scholarship record not found.")
    return row


def list_scholarships(conn: Any, active_only: bool = False) -> list[dict[str, Any]]:
    """List scholarships ordered by scholarship_id."""
    if active_only:
        return query_all(
            conn, "SELECT * FROM scholarships WHERE is_active = 1 ORDER BY scholarship_id ASC"
        )
    return query_all(conn, "SELECT * FROM scholarships ORDER BY scholarship_id ASC")


# ---------------------------------------------------------------------------
# FR7, FR8, FR14, FR15 & Business Rules 4-7: Eligibility Evaluation Engine
# ---------------------------------------------------------------------------

def _is_missing(value: Any) -> bool:
    return value is None or (isinstance(value, str) and value.strip() == "")


def check_eligibility(
    student: dict[str, Any], scholarship: dict[str, Any]
) -> dict[str, Any]:
    """
    Compare a student's details against a scholarship's configured mandatory criteria.

    Returns status:
    - 'Eligible': all configured mandatory criteria satisfied and no missing fields
    - 'Not Eligible': one or more configured criteria explicitly not satisfied
    - 'Incomplete Information': no unmet criteria found, but required student fields are missing
    """
    satisfied: list[str] = []
    unmet: list[str] = []
    missing: list[str] = []

    has_any_criterion = False

    # 1. Minimum Marks
    if scholarship.get("min_marks") is not None:
        has_any_criterion = True
        req_marks = float(scholarship["min_marks"])
        stu_marks = student.get("marks")
        if _is_missing(stu_marks):
            missing.append("marks")
        elif float(stu_marks) >= req_marks:
            satisfied.append(f"Marks ({float(stu_marks):.2f}) >= required ({req_marks:.2f})")
        else:
            unmet.append(f"Marks ({float(stu_marks):.2f}) below required ({req_marks:.2f})")

    # 2. Minimum Percentage
    if scholarship.get("min_percentage") is not None:
        has_any_criterion = True
        req_pct = float(scholarship["min_percentage"])
        stu_pct = student.get("percentage")
        if _is_missing(stu_pct):
            missing.append("percentage")
        elif float(stu_pct) >= req_pct:
            satisfied.append(f"Percentage ({float(stu_pct):.2f}%) >= required ({req_pct:.2f}%)")
        else:
            unmet.append(f"Percentage ({float(stu_pct):.2f}%) below required ({req_pct:.2f}%)")

    # 3. Minimum CGPA
    if scholarship.get("min_cgpa") is not None:
        has_any_criterion = True
        req_cgpa = float(scholarship["min_cgpa"])
        stu_cgpa = student.get("cgpa")
        if _is_missing(stu_cgpa):
            missing.append("cgpa")
        elif float(stu_cgpa) >= req_cgpa:
            satisfied.append(f"CGPA ({float(stu_cgpa):.2f}) >= required ({req_cgpa:.2f})")
        else:
            unmet.append(f"CGPA ({float(stu_cgpa):.2f}) below required ({req_cgpa:.2f})")

    # 4. Maximum Annual Family Income
    if scholarship.get("max_annual_income") is not None:
        has_any_criterion = True
        max_inc = float(scholarship["max_annual_income"])
        stu_inc = student.get("annual_income")
        if _is_missing(stu_inc):
            missing.append("annual_income")
        elif float(stu_inc) <= max_inc:
            satisfied.append(
                f"Annual income ({float(stu_inc):.2f}) within limit ({max_inc:.2f})"
            )
        else:
            unmet.append(
                f"Annual income ({float(stu_inc):.2f}) exceeds limit ({max_inc:.2f})"
            )

    # 5. Eligible Categories
    raw_categories = scholarship.get("eligible_categories")
    if raw_categories and str(raw_categories).strip().upper() != "ALL":
        has_any_criterion = True
        allowed_cats = [c.strip().upper() for c in str(raw_categories).split(",") if c.strip()]
        stu_cat = student.get("category")
        if _is_missing(stu_cat):
            missing.append("category")
        elif str(stu_cat).strip().upper() in allowed_cats:
            satisfied.append(f"Category ({stu_cat}) is in eligible categories ({raw_categories})")
        else:
            unmet.append(f"Category ({stu_cat}) not in eligible categories ({raw_categories})")

    # 6. Eligible Courses
    raw_courses = scholarship.get("eligible_courses")
    if raw_courses and str(raw_courses).strip().upper() != "ALL":
        has_any_criterion = True
        allowed_courses = [c.strip().upper() for c in str(raw_courses).split(",") if c.strip()]
        stu_course = student.get("course")
        if _is_missing(stu_course):
            missing.append("course")
        elif str(stu_course).strip().upper() in allowed_courses:
            satisfied.append(f"Course ({stu_course}) is in eligible courses ({raw_courses})")
        else:
            unmet.append(f"Course ({stu_course}) not in eligible courses ({raw_courses})")

    # 7. Semester Range
    min_sem = scholarship.get("min_semester")
    max_sem = scholarship.get("max_semester")
    if min_sem is not None or max_sem is not None:
        has_any_criterion = True
        stu_sem = student.get("semester")
        if _is_missing(stu_sem):
            missing.append("semester")
        else:
            sem_val = int(stu_sem)
            in_min = min_sem is None or sem_val >= int(min_sem)
            in_max = max_sem is None or sem_val <= int(max_sem)
            bounds_label = f"{min_sem or 1}-{max_sem or 12}"
            if in_min and in_max:
                satisfied.append(f"Semester ({sem_val}) is within range ({bounds_label})")
            else:
                unmet.append(f"Semester ({sem_val}) outside allowed range ({bounds_label})")

    if not has_any_criterion:
        raise ValidationError(
            "Selected scholarship has no eligibility criteria configured (Business Rule 4)."
        )

    if unmet:
        status = "Not Eligible"
    elif missing:
        status = "Incomplete Information"
    else:
        status = "Eligible"

    return {
        "student_id": student.get("student_id"),
        "usn": student.get("usn"),
        "student_name": student.get("name"),
        "scholarship_id": scholarship.get("scholarship_id"),
        "scholarship_name": scholarship.get("scholarship_name"),
        "status": status,
        "satisfied_criteria": satisfied,
        "unmet_criteria": unmet,
        "missing_fields": missing,
    }


def evaluate_and_save_eligibility(
    conn: Any,
    student_id: int,
    scholarship_id: int,
    current_user: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Evaluate eligibility and persist/update the latest result in eligibility_checks."""
    if current_user is not None:
        require_role(current_user, STAFF_ROLES)

    student = get_student(conn, student_id=student_id)
    scholarship = get_scholarship(conn, scholarship_id)
    result = check_eligibility(student, scholarship)

    checked_by = current_user.get("user_id") if current_user else None
    satisfied_json = json.dumps(result["satisfied_criteria"])
    unmet_json = json.dumps(result["unmet_criteria"])
    missing_json = json.dumps(result["missing_fields"])

    existing = query_one(
        conn,
        "SELECT check_id FROM eligibility_checks WHERE student_id = ? AND scholarship_id = ?",
        (student_id, scholarship_id),
    )

    if existing:
        execute_write(
            conn,
            """
            UPDATE eligibility_checks
            SET status = ?, satisfied_criteria = ?, unmet_criteria = ?,
                missing_fields = ?, checked_by = ?, checked_at = CURRENT_TIMESTAMP
            WHERE check_id = ?
            """,
            (
                result["status"],
                satisfied_json,
                unmet_json,
                missing_json,
                checked_by,
                existing["check_id"],
            ),
        )
    else:
        execute_write(
            conn,
            """
            INSERT INTO eligibility_checks
            (student_id, scholarship_id, status, satisfied_criteria, unmet_criteria, missing_fields, checked_by)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                student_id,
                scholarship_id,
                result["status"],
                satisfied_json,
                unmet_json,
                missing_json,
                checked_by,
            ),
        )

    return result


# ---------------------------------------------------------------------------
# FR11, FR12, FR13, FR18: Search, Filter, Dashboard Summary & Reports
# ---------------------------------------------------------------------------

def search_and_filter_records(
    conn: Any,
    query: str | None = None,
    scholarship_id: int | None = None,
    status: str | None = None,
) -> list[dict[str, Any]]:
    """
    Search students by name or USN and optionally filter by scholarship or status (FR13).
    """
    if status is not None and status not in VALID_STATUSES:
        raise ValidationError(f"Invalid status filter '{status}'. Must be one of {VALID_STATUSES}.")

    conditions: list[str] = []
    params: list[Any] = []

    if query and query.strip():
        like_term = f"%{query.strip().lower()}%"
        conditions.append("(LOWER(st.name) LIKE ? OR LOWER(st.usn) LIKE ?)")
        params.extend([like_term, like_term])

    if scholarship_id is not None or status is not None:
        if scholarship_id is not None:
            conditions.append("ec.scholarship_id = ?")
            params.append(scholarship_id)
        if status is not None:
            conditions.append("ec.status = ?")
            params.append(status)

        where_clause = f"WHERE {' AND '.join(conditions)}" if conditions else ""
        sql = f"""
            SELECT st.student_id, st.usn, st.name, st.course, st.semester,
                   st.percentage, st.cgpa, st.category, st.annual_income,
                   sc.scholarship_id, sc.scholarship_name,
                   ec.status, ec.satisfied_criteria, ec.unmet_criteria, ec.missing_fields, ec.checked_at
            FROM eligibility_checks ec
            JOIN students st ON st.student_id = ec.student_id
            JOIN scholarships sc ON sc.scholarship_id = ec.scholarship_id
            {where_clause}
            ORDER BY st.student_id ASC, sc.scholarship_id ASC
        """
        return query_all(conn, sql, tuple(params))

    where_clause = f"WHERE {' AND '.join(conditions)}" if conditions else ""
    sql = f"""
        SELECT st.*
        FROM students st
        {where_clause}
        ORDER BY st.student_id ASC
    """
    return query_all(conn, sql, tuple(params))


def get_dashboard_summary(conn: Any) -> dict[str, int]:
    """Return dashboard counts required by SRS Section 1.6 and FR12."""
    total_students = query_one(conn, "SELECT COUNT(*) AS cnt FROM students")["cnt"]
    total_scholarships = query_one(conn, "SELECT COUNT(*) AS cnt FROM scholarships")["cnt"]
    total_checks = query_one(conn, "SELECT COUNT(*) AS cnt FROM eligibility_checks")["cnt"]
    eligible_count = query_one(
        conn, "SELECT COUNT(*) AS cnt FROM eligibility_checks WHERE status = 'Eligible'"
    )["cnt"]
    not_eligible_count = query_one(
        conn, "SELECT COUNT(*) AS cnt FROM eligibility_checks WHERE status = 'Not Eligible'"
    )["cnt"]
    incomplete_count = query_one(
        conn,
        "SELECT COUNT(*) AS cnt FROM eligibility_checks WHERE status = 'Incomplete Information'",
    )["cnt"]
    unchecked_students_count = query_one(
        conn,
        """
        SELECT COUNT(*) AS cnt
        FROM students st
        WHERE NOT EXISTS (
            SELECT 1 FROM eligibility_checks ec WHERE ec.student_id = st.student_id
        )
        """,
    )["cnt"]

    return {
        "total_students": int(total_students),
        "total_scholarships": int(total_scholarships),
        "total_checks": int(total_checks),
        "eligible_count": int(eligible_count),
        "not_eligible_count": int(not_eligible_count),
        "incomplete_count": int(incomplete_count),
        "unchecked_students_count": int(unchecked_students_count),
    }


def _parse_json_list(raw: str | None) -> list[str]:
    if not raw:
        return []
    try:
        parsed = json.loads(raw)
        return parsed if isinstance(parsed, list) else [str(parsed)]
    except json.JSONDecodeError:
        return [raw]


def generate_eligibility_report(
    conn: Any,
    scholarship_id: int | None = None,
    status: str | None = None,
) -> list[dict[str, Any]]:
    """Generate structured eligibility report rows from latest stored checks (FR11)."""
    if scholarship_id is not None or status is not None:
        rows = search_and_filter_records(
            conn,
            query=None,
            scholarship_id=scholarship_id,
            status=status,
        )
    else:
        rows = query_all(
            conn,
            """
            SELECT st.student_id, st.usn, st.name, st.course, st.semester,
                   st.percentage, st.cgpa, st.category, st.annual_income,
                   sc.scholarship_id, sc.scholarship_name,
                   ec.status, ec.satisfied_criteria, ec.unmet_criteria, ec.missing_fields, ec.checked_at
            FROM eligibility_checks ec
            JOIN students st ON st.student_id = ec.student_id
            JOIN scholarships sc ON sc.scholarship_id = ec.scholarship_id
            ORDER BY sc.scholarship_name ASC, st.usn ASC
            """,
        )

    report: list[dict[str, Any]] = []
    for row in rows:
        report.append(
            {
                "usn": row["usn"],
                "student_name": row["name"],
                "course": row.get("course"),
                "semester": row.get("semester"),
                "category": row.get("category"),
                "percentage": row.get("percentage"),
                "cgpa": row.get("cgpa"),
                "annual_income": row.get("annual_income"),
                "scholarship_name": row["scholarship_name"],
                "status": row["status"],
                "satisfied_criteria": _parse_json_list(row.get("satisfied_criteria")),
                "unmet_criteria": _parse_json_list(row.get("unmet_criteria")),
                "missing_fields": _parse_json_list(row.get("missing_fields")),
                "checked_at": row.get("checked_at"),
            }
        )
    return report


def export_report_to_csv(report_rows: list[dict[str, Any]]) -> str:
    """Serialize eligibility report rows to CSV format (FR18)."""
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(
        [
            "USN",
            "Student Name",
            "Course",
            "Semester",
            "Category",
            "Percentage",
            "CGPA",
            "Annual Income",
            "Scholarship",
            "Eligibility Status",
            "Satisfied Criteria",
            "Unmet Criteria",
            "Missing Fields",
            "Checked At",
        ]
    )
    for row in report_rows:
        writer.writerow(
            [
                row.get("usn", ""),
                row.get("student_name", ""),
                row.get("course", ""),
                row.get("semester", ""),
                row.get("category", ""),
                row.get("percentage", ""),
                row.get("cgpa", ""),
                row.get("annual_income", ""),
                row.get("scholarship_name", ""),
                row.get("status", ""),
                "; ".join(row.get("satisfied_criteria", [])),
                "; ".join(row.get("unmet_criteria", [])),
                "; ".join(row.get("missing_fields", [])),
                row.get("checked_at", ""),
            ]
        )
    return output.getvalue()


if __name__ == "__main__":
    with db_session() as conn:
        students = list_students(conn)
        scholarships = list_scholarships(conn)
        print("Dashboard before checks:", get_dashboard_summary(conn))
        for stu in students:
            for sch in scholarships:
                res = evaluate_and_save_eligibility(conn, stu["student_id"], sch["scholarship_id"])
                print(
                    f"[{res['usn']} | {res['student_name']}] -> {res['scholarship_name']}: "
                    f"{res['status']} (missing={res['missing_fields']})"
                )
        print("Dashboard after checks:", get_dashboard_summary(conn))
