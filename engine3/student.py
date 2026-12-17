
from flask import request, redirect, flash, session
import sqlite3
from werkzeug.security import (
    check_password_hash,
    generate_password_hash
)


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

        if student:
            stored_password = student[2]

            # Check hashed password or legacy plain-text password
            if stored_password.startswith("scrypt:") or stored_password.startswith("pbkdf2:"):
                valid_password = check_password_hash(
                    stored_password, password
                )
            else:
                valid_password = stored_password == password

            if valid_password:

                # Upgrade old plain-text password to a hash
                if not stored_password.startswith(("scrypt:", "pbkdf2:")):
                    hashed_password = generate_password_hash(password)

                    cursor.execute(
                        "UPDATE students SET password = ? WHERE id = ?",
                        (hashed_password, student[0])
                    )
                    conn.commit()

                conn.close()

                session["student_id"] = student[0]
                session["student_name"] = student[1]

                return redirect("/student/dashboard")

        conn.close()
        flash("Invalid email or password.", "error")
        return redirect("/login")

    return redirect("/login")
