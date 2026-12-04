
from flask import request, redirect, flash, session
import sqlite3
from werkzeug.security import check_password_hash


def student_login():

    if request.method == "POST":

        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        conn = sqlite3.connect("scholarship.db")
        cursor = conn.cursor()

        cursor.execute(
            "SELECT id, name, password FROM students WHERE email = ?",
            (email,)
        )

        student = cursor.fetchone()
        conn.close()

        if student and check_password_hash(student[2], password):

            session["student_id"] = student[0]
            session["student_name"] = student[1]

            return redirect("/student/dashboard")

        flash("Invalid email or password.")
        return redirect("/login")

    return redirect("/login")
