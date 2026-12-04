
import sqlite3

from flask import (
    Flask,
    render_template,
    redirect,
    url_for,
    request,
    session,
    flash
)

from engine3.registration import register_student
from engine3.student import student_login
from engine3.admin import evaluate_eligibility


app = Flask(__name__)
app.secret_key = "scholarship_secret_key"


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
    return "Scholarship Eligibility Check Register"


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


# 7. ADMIN DASHBOARD
@app.route("/admin/dashboard")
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


# 8. ADMIN ELIGIBILITY EVALUATION
@app.route("/admin/evaluate", methods=["POST"])
def admin_evaluate():

    evaluate_eligibility()

    return redirect(url_for("admin_dashboard"))


# 9. RUN APPLICATION
if __name__ == "__main__":

    initialize_database()

    app.run(debug=True)
