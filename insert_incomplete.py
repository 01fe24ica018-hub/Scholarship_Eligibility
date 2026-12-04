
import sqlite3
from werkzeug.security import generate_password_hash

conn = sqlite3.connect("scholarship.db")
cursor = conn.cursor()

cursor.execute("""
    INSERT INTO students
    (name, email, phone, password, percentage, annual_income)
    VALUES (?, ?, ?, ?, ?, ?)
""", (
    "Incomplete Test Student",
    "incomplete@example.com",
    "9876543212",
    generate_password_hash("test12345"),
    None,
    200000
))

conn.commit()
conn.close()

print("Incomplete test student inserted successfully!")
