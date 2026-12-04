
from flask import request, redirect, flash
import sqlite3
from werkzeug.security import generate_password_hash


def register_student():
    if request.method == "POST":

        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        phone = request.form.get("phone", "").strip()
        password = request.form.get("password", "")

        # Validate student information
        if not all([name, email, phone, password]):
            flash("Please fill in all fields.")
            return redirect("/register")

        if len(password) < 8:
            flash("Password must contain at least 8 characters.")
            return redirect("/register")

        # Securely hash password
        hashed_password = generate_password_hash(password)

        try:
            conn = sqlite3.connect("scholarship.db")
            cursor = conn.cursor()

            cursor.execute("""
                INSERT INTO students
                (name, email, phone, password)
                VALUES (?, ?, ?, ?)
            """, (name, email, phone, hashed_password))

            conn.commit()
            conn.close()

            flash("Registration successful!")
            return redirect("/login")

        except sqlite3.IntegrityError:
            flash("Email is already registered.")
            return redirect("/register")

        except sqlite3.Error:
            flash("Database error. Please try again.")
            return redirect("/register")

    return redirect("/register")
