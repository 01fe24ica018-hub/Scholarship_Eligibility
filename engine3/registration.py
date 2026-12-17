
import sqlite3
from flask import request, redirect, flash, url_for
from werkzeug.security import generate_password_hash


def register_student():

    if request.method == "POST":

        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        phone = request.form.get("phone", "").strip()
        password = request.form.get("password", "")

        # Validate empty fields
        if not all([name, email, phone, password]):
            flash("Please fill in all fields.", "error")
            return redirect(url_for("register"))

        # Validate password
        if len(password) < 8:
            flash("Password must contain at least 8 characters.", "error")
            return redirect(url_for("register"))

        # Validate phone number
        if not phone.isdigit() or len(phone) != 10:
            flash("Please enter a valid 10-digit phone number.", "error")
            return redirect(url_for("register"))

        # Hash password
        hashed_password = generate_password_hash(password)

        conn = None

        try:
            conn = sqlite3.connect("scholarship.db")
            cursor = conn.cursor()

            cursor.execute("""
                INSERT INTO students
                (name, email, phone, password)
                VALUES (?, ?, ?, ?)
            """, (name, email, phone, hashed_password))

            conn.commit()

            flash("Registration successful! Please login.", "success")
            return redirect(url_for("login"))

        except sqlite3.IntegrityError:
            flash("This email is already registered.", "error")
            return redirect(url_for("register"))

        except sqlite3.Error as error:
            print("Database Error:", error)
            flash("Database error. Please try again.", "error")
            return redirect(url_for("register"))

        finally:
            if conn:
                conn.close()

    return redirect(url_for("register"))
