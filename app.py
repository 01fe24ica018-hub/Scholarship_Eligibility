
import os
import sqlite3
from functools import wraps

from flask import (
    Flask,
    render_template,
    redirect,
    url_for,
    request,
    session,
    flash
)

from werkzeug.security import check_password_hash

from engine3.registration import register_student
from engine3.student import student_login
from engine3.admin import evaluate_eligibility


app = Flask(__name__)

# Flask session security
app.secret_key = os.environ.get(
    "FLASK_SECRET_KEY",
    "change-this-development-secret-key"
)

# Admin credentials are configured through environment variables
ADMIN_EMAIL = os.environ.get(
    "ADMIN_EMAIL",
    "admin@scholarship.com"
).strip().lower()

ADMIN_PASSWORD_HASH = os.environ.get(
    "ADMIN_PASSWORD_HASH",
    ""
)


# ADMIN LOGIN PROTECTION
def admin_required(function):

    @wraps(function)
    def decorated_function(*args, **kwargs):

        if not session.get("admin_logged_in"):
            flash("Please login as admin to continue.", "error")
            return redirect(url_for("admin_login"))

        return function(*args, **kwargs)

    return decorated_function


# 1. DATABASE INITIALIZATION
def initialize_database():

    conn = sqlite3.connect("scholarship.db")
    cursor = conn.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS students (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT UNIQUE NOT NULL,
            phone TEXT NOT NULL,
            password TEXT NOT NULL,
            percentage REAL,
            annual_income REAL,
            eligibility TEXT
        )
    """)

    conn.commit()
    conn.close()


# 2. HOME PAGE
@app.route("/")
def home():

    return render_template("index.html")


# 3. STUDENT REGISTRATION
@app.route("/register", methods=["GET", "POST"])
def register():

    if request.method == "POST":
        return register_student()

    return render_template("register.html")


# 4. STUDENT LOGIN
@app.route("/login", methods=["GET", "POST"])
def login():

    if request.method == "POST":
        return student_login()

    return render_template("login.html")


# 5. STUDENT DASHBOARD
@app.route("/student/dashboard")
def student_dashboard():

    if "student_id" not in session:
        return redirect(url_for("login"))

    conn = sqlite3.connect("scholarship.db")
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()

    cursor.execute("""
        SELECT id, name, email, phone,
               percentage, annual_income, eligibility
        FROM students
        WHERE id = ?
    """, (session["student_id"],))

    student = cursor.fetchone()
    conn.close()

    if student is None:
        return redirect(url_for("login"))

    return render_template(
        "student_dashboard.html",
        student=student
    )


# 6. UPDATE ACADEMIC DETAILS
@app.route("/student/academic-details", methods=["POST"])
def update_academic_details():

    if "student_id" not in session:
        return redirect(url_for("login"))

    try:

        percentage = float(request.form.get("percentage"))
        income = float(request.form.get("annual_income"))

        if not 0 <= percentage <= 100:
            return "Percentage must be between 0 and 100"

        if income < 0:
            return "Annual income cannot be negative"

        conn = sqlite3.connect("scholarship.db")
        cursor = conn.cursor()

        cursor.execute("""
            UPDATE students
            SET percentage = ?,
                annual_income = ?,
                eligibility = NULL
            WHERE id = ?
        """, (
            percentage,
            income,
            session["student_id"]
        ))

        conn.commit()
        conn.close()

        flash("Academic details saved successfully!")

        return redirect(url_for("student_dashboard"))

    except (ValueError, TypeError):

        return "Please enter valid academic details"


# 7. ADMIN LOGIN
@app.route("/admin/login", methods=["GET", "POST"])
def admin_login():

    if session.get("admin_logged_in"):
        return redirect(url_for("admin_dashboard"))

    if request.method == "POST":

        email = request.form.get(
            "email", ""
        ).strip().lower()

        password = request.form.get(
            "password", ""
        )

        if not ADMIN_PASSWORD_HASH:
            flash(
                "Admin password is not configured.",
                "error"
            )

        elif (
            email == ADMIN_EMAIL
            and check_password_hash(
                ADMIN_PASSWORD_HASH,
                password
            )
        ):

            session["admin_logged_in"] = True
            session["admin_email"] = email

            flash("Admin login successful!", "success")

            return redirect(url_for("admin_dashboard"))

        else:

            flash(
                "Invalid admin email or password.",
                "error"
            )

    return render_template("admin_login.html")


# 8. ADMIN DASHBOARD
@app.route("/admin/dashboard")
@admin_required
def admin_dashboard():

    conn = sqlite3.connect("scholarship.db")
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()

    cursor.execute("""
        SELECT id, name, email, percentage,
               annual_income, eligibility
        FROM students
    """)

    students = cursor.fetchall()

    cursor.execute("""
        SELECT
            COUNT(*),
            SUM(CASE WHEN eligibility = 'Eligible'
                THEN 1 ELSE 0 END),
            SUM(CASE WHEN eligibility = 'Not Eligible'
                THEN 1 ELSE 0 END),
            SUM(CASE WHEN eligibility = 'Incomplete Information'
                THEN 1 ELSE 0 END)
        FROM students
    """)

    total, eligible, not_eligible, incomplete = cursor.fetchone()

    conn.close()

    return render_template(
        "admin_dashboard.html",
        students=students,
        total_students=total or 0,
        eligible_count=eligible or 0,
        not_eligible_count=not_eligible or 0,
        incomplete_count=incomplete or 0
    )


# 9. ADMIN ELIGIBILITY EVALUATION
@app.route("/admin/evaluate", methods=["POST"])
@admin_required
def admin_evaluate():

    evaluate_eligibility()

    return redirect(url_for("admin_dashboard"))


# 10. ADMIN LOGOUT
@app.route("/admin/logout", methods=["POST"])
@admin_required
def admin_logout():

    session.pop("admin_logged_in", None)
    session.pop("admin_email", None)

    flash("Admin logged out successfully.", "success")

    return redirect(url_for("admin_login"))


# 11. RUN APPLICATION
if __name__ == "__main__":

    initialize_database()

    app.run(debug=True)
